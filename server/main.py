import asyncio
import re
import hashlib
import hmac
import json
import os
import secrets
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import Body, Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import ai, db, ingest
from .feeds import CATEGORIES, CATEGORY_SLUGS
from .geo import COUNTRIES, REGIONS, countries_in_region
from .junior import JUNIOR_CATEGORIES, daily_cards, fun_fact_for, weekly_challenge, vocab_for

STATIC = os.path.join(os.path.dirname(__file__), "..", "static")


@asynccontextmanager
async def lifespan(app):
    db.init()
    task = asyncio.create_task(ingest.loop(int(os.environ.get("WORLDVIEW_REFRESH_SECONDS", "600"))))
    yield
    task.cancel()


app = FastAPI(title="WORLDVIEW", lifespan=lifespan)


# ------------------------------------------------------------------ public-hosting safety

_HITS = {}


def _client_ip(request: Request):
    xf = request.headers.get("x-forwarded-for")
    return xf.split(",")[0].strip() if xf else (request.client.host if request.client else "?")


def _limit(name, n, window):
    """Per-visitor rate limit (in memory). Protects AI credit and the server on a public site."""
    def dep(request: Request):
        ip, now = _client_ip(request), time.time()
        q = _HITS.setdefault((name, ip), [])
        q[:] = [t for t in q if now - t < window]
        if len(q) >= n:
            raise HTTPException(429, "You're going a little fast. Please wait a few minutes and try again.")
        q.append(now)
        if len(_HITS) > 5000:
            for k in [k for k, v in _HITS.items() if not v or now - v[-1] > window][:2000]:
                _HITS.pop(k, None)
    return dep


ai_limit = Depends(_limit("ai", int(os.environ.get("WORLDVIEW_AI_PER_10MIN", "25")), 600))
explain_limit = Depends(_limit("explain", int(os.environ.get("WORLDVIEW_EXPLAIN_PER_HOUR", "30")), 3600))


def admin_only(request: Request, x_admin_token: str = Header(None)):
    """Maintenance endpoints: this computer only, or a matching WORLDVIEW_ADMIN_TOKEN."""
    token = os.environ.get("WORLDVIEW_ADMIN_TOKEN")
    local = (request.client.host if request.client else "") in ("127.0.0.1", "::1") and not request.headers.get("x-forwarded-for")
    if not (local or (token and x_admin_token and hmac.compare_digest(token, x_admin_token))):
        raise HTTPException(403, "Not allowed")


class SecurityHeaders:
    """Pure ASGI middleware (safe for streaming responses): adds basic hardening headers."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def wrapped(msg):
            if msg["type"] == "http.response.start":
                h = msg.setdefault("headers", [])
                h += [(b"x-content-type-options", b"nosniff"), (b"referrer-policy", b"strict-origin-when-cross-origin"),
                      (b"x-frame-options", b"SAMEORIGIN"), (b"permissions-policy", b"geolocation=(), camera=(), microphone=()")]
            await send(msg)
        await self.app(scope, receive, wrapped)


app.add_middleware(SecurityHeaders)


@app.get("/healthz")
def healthz():
    return {"ok": True, "last_ingest": int(db.meta_get("last_ingest", 0) or 0)}



# ------------------------------------------------------------------ helpers

def uid(x_user_id):
    if not x_user_id or len(x_user_id) > 64:
        raise HTTPException(400, "Missing X-User-Id")
    c = db.conn()
    if not c.execute("SELECT 1 FROM users WHERE id=?", (x_user_id,)).fetchone():
        c.execute("INSERT INTO users(id,created_at) VALUES(?,?)", (x_user_id, int(time.time())))
        c.commit()
    return x_user_id


def articles(cats=None, country=None, region=None, kind="article", limit=20, offset=0, hours=None, need_image=False,
             text=None, exclude=(), dedupe=True, order="recent", countries_any=None, not_grim=False, sources=None, full=False, allow_video_pages=False):
    where, params = ["a.kind=?"], [kind]
    if kind == "article" and not allow_video_pages:
        where.append("a.is_video=0")  # stories whose link is a video page belong in the video strip, not the news lists
    if cats:
        where.append("(" + " OR ".join("a.categories LIKE ?" for _ in cats) + ")")
        params += [f'%"{c}"%' for c in cats]
    if country:
        where.append("a.countries LIKE ?")
        params.append(f'%"{country}"%')
    if region:
        codes = [c["code"] for c in countries_in_region(region)]
        where.append("(" + " OR ".join("a.primary_country=?" for _ in codes) + ")")
        params += codes
    if countries_any:
        where.append("(" + " OR ".join("a.countries LIKE ?" for _ in countries_any) + ")")
        params += [f'%"{c}"%' for c in countries_any]
    if hours:
        where.append("a.published_at > ?")
        params.append(int(time.time()) - hours * 3600)
    if need_image:
        where.append("a.image IS NOT NULL AND a.image != ''")
    if not_grim:
        where.append("a.grim=0")
    if full:
        where.append("a.full_text IS NOT NULL")
    if sources:
        where.append("(" + " OR ".join("a.source=?" for _ in sources) + ")")
        params += sources
    if exclude:
        where.append("a.id NOT IN (%s)" % ",".join("?" * len(exclude)))
        params += list(exclude)
    if text:
        q = ai._fts_query(text)
        if q:
            where.append("a.id IN (SELECT rowid FROM articles_fts WHERE articles_fts MATCH ?)")
            params.append(q)
    orderby = {"recent": "a.published_at DESC", "views": "a.views DESC, a.published_at DESC",
               "story": "COALESCE(cl.size,1) DESC, a.published_at DESC"}[order]
    sql = f"""SELECT a.*, COALESCE(cl.size,1) AS cluster_size FROM articles a LEFT JOIN clusters cl ON cl.id=a.cluster_id
              WHERE {' AND '.join(where)} ORDER BY {orderby} LIMIT ? OFFSET ?"""
    fetch = (limit + offset) * (3 if dedupe else 1) + 20
    rows = db.conn().execute(sql, params + [fetch, 0]).fetchall()
    out, seen = [], set()
    for r in rows:
        if dedupe and r["cluster_id"]:
            if r["cluster_id"] in seen:
                continue
            seen.add(r["cluster_id"])
        d = db.row_to_article(r)
        d["cluster_size"] = r["cluster_size"]
        out.append(d)
    return out[offset: offset + limit]


def ids(lst):
    return [a["id"] for a in lst]


def brief(a):
    return a


# ------------------------------------------------------------------ meta

_refreshing = False


async def _catch_up():
    """After sleep or downtime the 10-minute timer is behind: refresh once, in the background."""
    global _refreshing
    _refreshing = True
    try:
        await ingest.run_once()
    except Exception:
        pass
    finally:
        _refreshing = False


@app.get("/api/meta")
async def meta():
    last = int(db.meta_get("last_ingest", 0) or 0)
    if not _refreshing and time.time() - last > 15 * 60:
        asyncio.create_task(_catch_up())
    return {
        "categories": [{"slug": s, "label": l, "description": d} for s, l, d in CATEGORIES],
        "regions": [{"slug": k, "label": v} for k, v in REGIONS.items()],
        "countries": [{"code": c["code"], "name": c["name"], "lat": c["lat"], "lng": c["lng"], "regions": c["regions"]}
                      for c in sorted(COUNTRIES.values(), key=lambda c: c["name"])],
        "ai_available": ai.available(), "model": ai.MODEL if ai.available() else None,
        "last_ingest": last, "refreshing": _refreshing,
        "article_count": db.conn().execute("SELECT COUNT(*) FROM articles").fetchone()[0],
        "junior_categories": JUNIOR_CATEGORIES,
        "now": int(time.time()),
    }


@app.get("/api/publishers")
def publishers():
    rows = db.conn().execute("SELECT DISTINCT source FROM articles WHERE source IS NOT NULL ORDER BY source COLLATE NOCASE").fetchall()
    return [r[0] for r in rows if r[0]]


@app.get("/robots.txt", include_in_schema=False)
def robots(request: Request):
    base = str(request.base_url).rstrip("/")
    return Response("User-agent: *\nAllow: /\nDisallow: /api/\nSitemap: %s/sitemap.xml\n" % base, media_type="text/plain")


@app.get("/sitemap.xml", include_in_schema=False)
def sitemap(request: Request):
    base = str(request.base_url).rstrip("/")
    paths = ["", "live", "regions", "map", "full", "quiz", "ai", "about", "sources", "privacy", "terms"] + ["c/" + s for s, _, _ in CATEGORIES]
    body = "".join("<url><loc>%s/#/%s</loc></url>" % (base, p) for p in paths)
    return Response('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">%s</urlset>' % body, media_type="application/xml")


@app.post("/api/refresh", dependencies=[Depends(admin_only)])
async def refresh():
    return await ingest.run_once()


# ------------------------------------------------------------------ homepage & lists

@app.get("/api/home")
def home(x_user_id: str = Header(None)):
    used = []

    def take(lst):
        used.extend(ids(lst))
        return lst

    top_story = articles(cats=["world", "politics", "business"], hours=24, need_image=True, order="story", limit=12, dedupe=True)
    def _hot(size, ts):
        """Bigger stories rank higher, but the score halves every 5 hours so fresh news takes over."""
        return max(size, 1) * 0.5 ** (max(0, time.time() - ts) / 3600 / 5)
    top_story.sort(key=lambda a: -_hot(a["cluster_size"], a["published_at"]))
    featured = top_story[0] if top_story else (articles(need_image=True, limit=1) or [None])[0]
    if featured:
        used.append(featured["id"])
    side = take(articles(cats=["world", "politics"], hours=24, need_image=True, order="story", limit=4, exclude=used))
    ticker = articles(hours=8, order="recent", limit=14, cats=["world", "politics", "business", "technology", "science"])
    top = take(articles(cats=["world"], hours=36, limit=9, exclude=used))
    trending_clusters = db.conn().execute(
        "SELECT id,label,size,last_seen FROM clusters WHERE last_seen>? AND size>=2 ORDER BY last_seen DESC LIMIT 60",
        (int(time.time()) - 24 * 3600,)).fetchall()
    trending_clusters = sorted(trending_clusters, key=lambda cl: -_hot(cl["size"], cl["last_seen"]))[:8]
    trending = []
    for cl in trending_clusters:
        rows = db.conn().execute("SELECT * FROM articles WHERE cluster_id=? AND is_video=0 ORDER BY (image IS NOT NULL AND image!='') DESC, published_at DESC LIMIT 1", (cl["id"],)).fetchall()
        if rows:
            a = db.row_to_article(rows[0])
            a["cluster_size"] = cl["size"]
            a["sources"] = [r[0] for r in db.conn().execute("SELECT DISTINCT source FROM articles WHERE cluster_id=?", (cl["id"],))]
            trending.append(a)
    used.extend(ids(trending))
    personal = []
    if x_user_id:
        personal = take(personalised(x_user_id, exclude=used, limit=6))
    business = take(articles(cats=["business", "economics", "markets"], hours=48, limit=6, exclude=used))
    tech = take(articles(cats=["technology", "ai", "science", "space"], hours=72, limit=7, need_image=True, exclude=used))
    visual = take(articles(cats=["world", "climate", "culture", "travel"], hours=72, limit=7, need_image=True, exclude=used))
    videos = articles(kind="video", limit=8, hours=24 * 5)
    most_read = articles(order="views", hours=48, limit=6, exclude=ids(videos)) if _has_views() else sorted(articles(order="story", hours=24, limit=20, exclude=ids(videos)), key=lambda a: -_hot(a["cluster_size"], a["published_at"]))[:6]
    editorial = take(articles(cats=["opinion", "investigations", "explainers", "history"], hours=24 * 7, need_image=True, limit=4, exclude=used))
    full_reads = articles(full=True, hours=24 * 5, limit=6, need_image=True)
    good = articles(cats=["good-news"], hours=24 * 7, limit=3, need_image=True, not_grim=True)
    return {"featured": featured, "side": side, "ticker": ticker, "top": top, "trending": trending, "personal": personal,
            "business": business, "tech": tech, "visual": visual, "videos": videos, "most_read": most_read,
            "editorial": editorial, "good": good, "full_reads": full_reads}


def _has_views():
    return db.conn().execute("SELECT COUNT(*) FROM articles WHERE views>2").fetchone()[0] >= 6


def personalised(user, exclude=(), limit=8):
    c = db.conn()
    f = c.execute("SELECT kind,value FROM follows WHERE user_id=?", (user,)).fetchall()
    cats = [r["value"] for r in f if r["kind"] == "category"]
    countries = [r["value"] for r in f if r["kind"] == "country"]
    topics = [r["value"] for r in f if r["kind"] == "topic"]
    seen = c.execute("""SELECT a.categories FROM reads r JOIN articles a ON a.id=r.article_id WHERE r.user_id=?
                        ORDER BY r.read_at DESC LIMIT 40""", (user,)).fetchall()
    inferred = {}
    for r in seen:
        for cat in json.loads(r[0]):
            inferred[cat] = inferred.get(cat, 0) + 1
    inferred_top = [k for k, _ in sorted(inferred.items(), key=lambda kv: -kv[1]) if k not in ("world", "live")][:3]
    pool = []
    if countries:
        pool += articles(countries_any=countries, hours=72, limit=limit, exclude=exclude)
    if cats or inferred_top:
        pool += articles(cats=list(dict.fromkeys(cats + inferred_top)), hours=72, limit=limit, exclude=exclude)
    for t in topics[:4]:
        pool += articles(text=t, hours=96, limit=3, exclude=exclude)
    out, s = [], set()
    for a in sorted(pool, key=lambda a: -a["published_at"]):
        if a["id"] not in s:
            s.add(a["id"])
            out.append(a)
    for a in out:
        a["why"] = "Because you follow " + (
            next((COUNTRIES[x]["name"] for x in a["countries"] if x in countries), None)
            or next((x for x in a["categories"] if x in cats), None)
            or "topics like this") if (countries or cats) else "Based on what you read"
    return out[:limit]


@app.get("/api/personal")
def personal(x_user_id: str = Header(None), limit: int = 12):
    user = uid(x_user_id)
    items = personalised(user, limit=limit)
    if not items:
        items = articles(cats=["world"], limit=limit, hours=48)
        for a in items:
            a["why"] = "Top story. Follow countries and topics to personalise this."
    return items


@app.get("/api/articles")
def list_articles(category: str = None, country: str = None, region: str = None, q: str = None, kind: str = "article",
                  limit: int = Query(24, le=100), offset: int = 0, hours: int = None, image: bool = False, order: str = "recent", full: bool = False):
    if category and category not in CATEGORY_SLUGS:
        raise HTTPException(404, "Unknown category")
    return articles(cats=[category] if category else None, country=country, region=region, text=q, kind=kind,
                    limit=limit, offset=offset, hours=hours, need_image=image, order=order, full=full)


@app.get("/api/search")
def search(q: str, limit: int = 30):
    arts = articles(text=q, limit=limit, dedupe=False, order="recent")
    vids = articles(text=q, kind="video", limit=6, dedupe=False)
    return {"articles": arts, "videos": vids}


@app.get("/api/category/{slug}")
def category_page(slug: str):
    if slug not in CATEGORY_SLUGS:
        raise HTTPException(404, "Unknown category")
    label = next(l for s, l, d in CATEGORIES if s == slug)
    desc = next(d for s, l, d in CATEGORIES if s == slug)
    if slug == "live":
        return live()
    hero = articles(cats=[slug], hours=72, need_image=True, order="story", limit=1) or articles(cats=[slug], limit=1)
    used = ids(hero)
    top = articles(cats=[slug], hours=72, order="story", limit=5, exclude=used, need_image=True)
    used += ids(top)
    latest = articles(cats=[slug], limit=18, exclude=used)
    used += ids(latest)
    # trending topics: most frequent title tokens in the category over 48h
    from collections import Counter
    cnt = Counter()
    for a in articles(cats=[slug], hours=48, limit=80, dedupe=False):
        for t in ingest.tokens(a["title"]):
            cnt[t] += 1
    topics = [t for t, n in cnt.most_common(40) if n >= 3 and len(t) > 4][:8]
    reports = articles(cats=[slug], hours=24 * 7, limit=4, need_image=True, order="story", exclude=used)
    videos = articles(kind="video", cats=[slug], limit=4, hours=24 * 10)
    if len(videos) < 3:
        videos += articles(kind="video", limit=4 - len(videos), hours=24 * 4, exclude=ids(videos))
    recommended = articles(cats=[slug], hours=24 * 5, limit=4, order="views", exclude=used + ids(reports))
    return {"slug": slug, "label": label, "description": desc, "hero": hero[0] if hero else None, "top": top, "latest": latest,
            "trending_topics": topics, "featured": reports, "videos": videos, "recommended": recommended}


@app.get("/api/country/{code}")
def country_page(code: str):
    code = code.upper()
    c = COUNTRIES.get(code)
    if not c:
        raise HTTPException(404, "Unknown country")
    sections = {}
    for key, cats in (("politics", ["politics"]), ("economy", ["business", "economics", "markets"]),
                      ("technology", ["technology", "ai", "science"]), ("sports", ["sports"]), ("culture", ["culture", "entertainment", "film-tv"])):
        sections[key] = articles(country=code, cats=cats, hours=24 * 5, limit=4)
    latest = articles(country=code, hours=24 * 4, limit=20, need_image=False)
    hero = next((a for a in latest if a["image"]), None)
    return {"country": {k: c[k] for k in ("code", "name", "lat", "lng", "regions")}, "hero": hero, "latest": latest, "sections": sections,
            "videos": articles(kind="video", country=code, limit=3, hours=24 * 14)}


@app.get("/api/region/{slug}")
def region_page(slug: str):
    if slug not in REGIONS:
        raise HTTPException(404, "Unknown region")
    cs = countries_in_region(slug)
    latest = articles(region=slug, hours=24 * 4, limit=24)
    hero = next((a for a in latest if a["image"]), None)
    counts = {}
    for r in db.conn().execute("SELECT primary_country, COUNT(*) n FROM articles WHERE published_at>? AND primary_country IS NOT NULL GROUP BY 1", (int(time.time()) - 4 * 86400,)):
        counts[r[0]] = r[1]
    return {"slug": slug, "label": REGIONS[slug], "hero": hero, "latest": latest,
            "countries": sorted([{"code": c["code"], "name": c["name"], "count": counts.get(c["code"], 0)} for c in cs], key=lambda c: (-c["count"], c["name"]))}


# ------------------------------------------------------------------ article

@app.get("/api/article/{aid}")
def article(aid: int, x_user_id: str = Header(None)):
    c = db.conn()
    r = c.execute("SELECT a.*, COALESCE(cl.size,1) AS cluster_size FROM articles a LEFT JOIN clusters cl ON cl.id=a.cluster_id WHERE a.id=?", (aid,)).fetchone()
    if not r:
        raise HTTPException(404, "Article not found")
    c.execute("UPDATE articles SET views=views+1 WHERE id=?", (aid,))
    if x_user_id:
        uid(x_user_id)
        c.execute("INSERT INTO reads(user_id,article_id,read_at) VALUES(?,?,?)", (x_user_id, aid, int(time.time())))
    c.commit()
    a = db.row_to_article(r, full=True)
    a["cluster_size"] = r["cluster_size"]
    same = []
    if r["cluster_id"]:
        same = [db.row_to_article(x) for x in c.execute("SELECT * FROM articles WHERE cluster_id=? AND id!=? ORDER BY published_at DESC LIMIT 8", (r["cluster_id"], aid))]
    rel_text = a["title"]
    related = [x for x in articles(text=rel_text, hours=24 * 10, limit=8, exclude=[aid] + ids(same)) if x["id"] != aid][:6]
    videos = articles(kind="video", text=" ".join(list(ingest.tokens(a["title"]))[:6]), limit=3, hours=24 * 21) if a["kind"] == "article" else []
    words = len(re.sub(r"<[^>]+>", " ", a["full_text"]).split()) if a.get("full_text") else len((a["summary"] or "").split())
    rc = {r[0]: r[1] for r in c.execute("SELECT emoji, COUNT(*) FROM reactions WHERE article_id=? GROUP BY emoji", (aid,))}
    mine = c.execute("SELECT emoji FROM reactions WHERE user_id=? AND article_id=?", (x_user_id, aid)).fetchone() if x_user_id else None
    bookmarked = bool(x_user_id and c.execute("SELECT 1 FROM bookmarks WHERE user_id=? AND article_id=?", (x_user_id, aid)).fetchone())
    return {"reactions": {"counts": rc, "mine": mine[0] if mine else None}, "article": a, "same_story": same, "related": related, "videos": videos, "bookmarked": bookmarked,
            "what_to_know": [s.strip() for s in _sentences(a["summary"])[:3]] if words > 25 else [],
            "reading_minutes": max(1, round(words / 220)),
            "gallery": [x["image"] for x in same + related if x.get("image")][:3]}


def _story_rows(aid):
    """The story's base article plus only reports that are genuinely about the same thing (same cluster or strong word overlap)."""
    c = db.conn()
    a = c.execute("SELECT * FROM articles WHERE id=?", (aid,)).fetchone()
    if not a:
        raise HTTPException(404, "Article not found")
    base_t = ingest.tokens(a["title"])
    base_all = base_t | ingest.tokens((a["summary"] or "")[:300])
    pool = {}
    if a["cluster_id"]:
        for r in c.execute("SELECT * FROM articles WHERE cluster_id=? AND is_video=0 ORDER BY published_at DESC LIMIT 14", (a["cluster_id"],)):
            t = ingest.tokens(r["title"])
            # clusters can chain loosely related stories: keep only members that really share the subject
            if r["id"] == aid or (len(base_t & t) >= 1 and len(base_all & (t | ingest.tokens((r["summary"] or "")[:300]))) >= 3):
                pool[r["id"]] = r
    for r in ai.retrieve(f"{a['title']} {a['summary'] or ''}", k=12, days=14, article_id=aid):
        if r["is_video"] or r["id"] in pool:
            continue
        t = ingest.tokens(r["title"])
        if len(base_t & t) >= 2 and len(base_all & (t | ingest.tokens((r["summary"] or "")[:300]))) >= 4:
            pool[r["id"]] = r
    pool.pop(aid, None)
    rows = [a] + sorted(pool.values(), key=lambda r: -r["published_at"])[:11]
    return a, rows


def _story_key(aid, rows):
    return f"explain:{aid}:" + ",".join(str(r["id"]) for r in rows)


_JUNK = re.compile(r"(appeared first on|continue reading|read more|click here|subscribe|sign up|newsletter|follow us|advertisement|\bphoto:|\bimage:|\bwatch:|\blisten:)", re.I)
_DATELINE = re.compile(r"^[A-Z][A-Z .'’/-]{2,30}(?:,[^-–—]{0,28})?\s[-–—]\s+")


def _sents(text):
    t = re.sub(r"\s+", " ", text or "").strip()
    t = _DATELINE.sub("", t)
    out = []
    for p in re.split(r"(?<=[.!?])[\"”’']?\s+(?=[A-Z0-9\"“‘'])", t):
        p = p.strip()
        if len(p) < 35 or len(p) > 250 or _JUNK.search(p) or p.endswith(("…", "...")):
            continue
        if p[-1] not in ".!?\"”’'":
            p += "."
        out.append(p)
    return out


def _brief(rows, base_id):
    """Write the story in plain paragraphs from what publishers said. Every sentence is a publisher's own, with sources shown."""
    base = next(r for r in rows if r["id"] == base_id)
    anchor = ingest.tokens(base["title"]) | ingest.tokens((base["summary"] or "")[:300])
    items = []   # {text, toks, srcs:{n:source}, base:bool}
    for n, r in enumerate(rows, 1):
        for sent in _sents(r["summary"]):
            tk = ingest.tokens(sent)
            if not tk or (r["id"] != base_id and not (anchor & tk)):
                continue
            for it in items:
                inter = len(tk & it["toks"])
                if inter / max(1, min(len(tk), len(it["toks"]))) >= 0.7 and inter / max(1, len(tk | it["toks"])) >= 0.5:
                    it["srcs"][n] = r["source"]
                    if len(sent) > len(it["text"]) and not it["base"]:
                        it["text"], it["toks"] = sent, tk
                    break
            else:
                items.append({"text": sent, "toks": tk, "srcs": {n: r["source"]}, "base": r["id"] == base_id})
    if not items:
        return {"paragraphs": [], "publishers": 1}
    lead = [i for i in items if i["base"]]
    rest = sorted([i for i in items if not i["base"]], key=lambda i: (-len(i["srcs"]), -len(i["text"])))
    ordered = (lead + rest)[:14]
    paras, cur = [], []
    for it in ordered:
        cur.append(it)
        if len(cur) == (2 if not paras else 3):
            paras.append(cur); cur = []
    if cur:
        paras.append(cur)
    out = []
    for g in paras:
        srcs = {}
        for it in g:
            srcs.update(it["srcs"])
        out.append({"text": " ".join(i["text"] for i in g), "sources": [{"n": n, "source": srcs[n]} for n in sorted(srcs)]})
    return {"paragraphs": out, "publishers": len({r["source"] for r in rows})}


@app.get("/api/article/{aid}/story")
def article_story(aid: int):
    """Everything WORLDVIEW knows about this story: each publisher's account, a timeline, and (if cached) an AI explainer."""
    a, rows = _story_rows(aid)
    cov = [{"n": i + 1, "id": r["id"], "source": r["source"], "title": r["title"], "summary": r["summary"] or "", "url": r["url"],
            "published_at": r["published_at"], "image": r["image"] or None, "is_base": r["id"] == aid} for i, r in enumerate(rows)]
    timeline = sorted(cov, key=lambda x: x["published_at"])
    hit = db.conn().execute("SELECT value FROM ai_cache WHERE key=?", (_story_key(aid, rows),)).fetchone()
    return {"coverage": cov, "timeline": timeline, "publishers": len({c["source"] for c in cov}), "brief": _brief(rows, aid),
            "base_full": bool(a["full_text"]), "ai_available": ai.available(), "explainer": json.loads(hit[0]) if hit else None}


@app.post("/api/article/{aid}/explainer", dependencies=[explain_limit])
def article_explainer(aid: int):
    if not ai.available():
        raise HTTPException(503, "AI is not configured")
    a, rows = _story_rows(aid)
    key = _story_key(aid, rows)
    c = db.conn()
    hit = c.execute("SELECT value FROM ai_cache WHERE key=?", (key,)).fetchone()
    if hit:
        return json.loads(hit[0])
    today = time.strftime("%d %B %Y", time.gmtime())
    txt = ai.complete(
        "You write the long-read explainer on a story page in WORLDVIEW, a global news platform. "
        f"Today is {today}. Use ONLY the numbered REPORTING provided: headlines and publisher summaries. "
        "Cite every factual claim with bracketed numbers like [1] or [2][3]; never cite a number that is not listed. "
        "Never invent quotes, numbers, names or dates. Where publishers differ, attribute each view to its publisher. "
        "You may add short, clearly flagged background from general knowledge (say it is background and may be dated). "
        "If the reporting is thin, say what is not yet known rather than padding. Be even-handed on contested politics.\n\n"
        "Write 350-550 words in Markdown with these sections as ## headings: What happened; Why it matters; Who is involved; "
        "How the coverage differs (omit if only one publisher); What we don't know yet. Short paragraphs, plain language, no preamble.",
        "REPORTING:\n\n" + ai.context_block(rows), max_tokens=1800, effort="medium")
    if not txt:
        raise HTTPException(502, "The AI service did not return an explainer")
    data = {"text": txt.strip(), "model": ai.MODEL, "n": len(rows), "generated_at": int(time.time())}
    c.execute("INSERT OR REPLACE INTO ai_cache(key,value,created_at) VALUES(?,?,?)", (key, json.dumps(data), int(time.time())))
    c.commit()
    return data


def _sentences(t):
    import re
    return [s for s in re.split(r"(?<=[.!?])\s+", t or "") if len(s) > 25]


# ------------------------------------------------------------------ map

@app.get("/api/map")
def world_map(category: str = None, hours: int = 72, per_country: int = 4):
    items = articles(cats=[category] if category else None, hours=hours, limit=500, dedupe=True)
    by = {}
    for a in items:
        cc = a["primary_country"]
        if cc and cc in COUNTRIES:
            by.setdefault(cc, []).append(a)
    markers = []
    for cc, lst in by.items():
        c = COUNTRIES[cc]
        markers.append({"country": cc, "name": c["name"], "lat": c["lat"], "lng": c["lng"], "count": len(lst),
                        "location_precision": "country",   # centroid only; never an exact event location
                        "stories": lst[:per_country]})
    markers.sort(key=lambda m: -m["count"])
    return {"markers": markers, "note": "Markers sit at the centre of the country each story is about. They show which country a story relates to, not where exactly it happened. Country tagging is automatic and can be wrong."}


# ------------------------------------------------------------------ live

@app.get("/api/live")
def live():
    c = db.conn()
    since = int(time.time()) - 24 * 3600
    cl = c.execute("SELECT * FROM clusters WHERE last_seen>? AND size>=2 ORDER BY last_seen DESC, size DESC LIMIT 14", (since,)).fetchall()
    stories = []
    for k in cl:
        arts = [db.row_to_article(r) for r in c.execute("SELECT * FROM articles WHERE cluster_id=? ORDER BY published_at DESC", (k["id"],))]
        stories.append({"id": k["id"], "label": k["label"], "size": k["size"], "first_seen": k["first_seen"], "last_seen": k["last_seen"],
                        "sources": sorted({a["source"] for a in arts}), "image": next((a["image"] for a in arts if a["image"]), None),
                        "latest": arts[:3]})
    live_posts = articles(cats=["live"], hours=48, limit=8, dedupe=False)
    feed = articles(hours=6, limit=40, dedupe=False, cats=["world", "politics", "business", "technology", "science", "climate", "health"])
    return {"label": "Live Coverage", "slug": "live", "stories": stories, "live_posts": live_posts, "feed": feed,
            "note": "Developing stories are detected automatically when several publishers report the same event. Refreshed every 5 minutes."}


@app.get("/api/live/{cid}")
def live_story(cid: int):
    c = db.conn()
    k = c.execute("SELECT * FROM clusters WHERE id=?", (cid,)).fetchone()
    if not k:
        raise HTTPException(404, "Story not found")
    arts = [db.row_to_article(r) for r in c.execute("SELECT * FROM articles WHERE cluster_id=? ORDER BY published_at ASC", (cid,))]
    return {"id": cid, "label": k["label"], "timeline": arts, "sources": sorted({a["source"] for a in arts}),
            "hero": next((a for a in reversed(arts) if a["image"]), None)}


# ------------------------------------------------------------------ AI endpoints

def sse(gen):
    return StreamingResponse(gen, media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


def save_turn(user, conv_id, mode, question, answer, sources, article_id=None, topic=None):
    c = db.conn()
    now = int(time.time())
    if not conv_id:
        cur = c.execute("INSERT INTO conversations(user_id,title,topic,mode,article_id,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
                        (user, question[:80], topic, mode, article_id, now, now))
        conv_id = cur.lastrowid
    c.execute("INSERT INTO messages(conversation_id,role,content,created_at) VALUES(?,?,?,?)", (conv_id, "user", question, now))
    c.execute("INSERT INTO messages(conversation_id,role,content,sources,created_at) VALUES(?,?,?,?,?)",
              (conv_id, "assistant", answer, json.dumps(sources), now))
    c.execute("UPDATE conversations SET updated_at=? WHERE id=?", (now, conv_id))
    c.commit()
    return conv_id


def history(conv_id, user, limit=10):
    if not conv_id:
        return []
    c = db.conn()
    if not c.execute("SELECT 1 FROM conversations WHERE id=? AND user_id=?", (conv_id, user)).fetchone():
        raise HTTPException(404, "Conversation not found")
    rows = c.execute("SELECT role,content FROM messages WHERE conversation_id=? ORDER BY id DESC LIMIT ?", (conv_id, limit)).fetchall()
    return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]


def run_ai(user, mode, question, conv_id, rows, article_id=None, topic=None, effort="low", age=None, extra=None):
    prior = history(conv_id, user)
    messages = prior + [{"role": "user", "content": question}]
    buf, srcs = [], ai.source_cards(rows)

    def gen():
        cid = conv_id
        for chunk in ai.stream_answer(mode, messages, rows, age=age, effort=effort, extra_instruction=extra):
            if chunk.startswith("event: delta"):
                try:
                    buf.append(json.loads(chunk.split("data: ", 1)[1])["text"])
                except Exception:
                    pass
            if chunk.startswith("event: done"):
                answer = "".join(buf)
                if answer:
                    cid = save_turn(user, conv_id, mode, question, answer, srcs, article_id, topic)
                yield f"event: conversation\ndata: {json.dumps({'id': cid})}\n\n"
            yield chunk
    return sse(gen())


@app.post("/api/ai/chat", dependencies=[ai_limit])
def ai_chat(body: dict = Body(...), x_user_id: str = Header(None)):
    user = uid(x_user_id)
    q = (body.get("message") or "").strip()
    if not q or len(q) > 2000:
        raise HTTPException(400, "Message is required (max 2000 characters)")
    mode = body.get("mode", "chat")
    if mode not in ("chat", "research", "factcheck"):
        raise HTTPException(400, "Bad mode")
    k = 14 if mode == "research" else 9
    # follow-up questions are short; retrieve on the combined recent user turns so context carries over
    prior = history(body.get("conversation_id"), user)
    retr_q = q if len(q.split()) > 5 or not prior else " ".join([m["content"] for m in prior if m["role"] == "user"][-2:] + [q])
    rows = ai.retrieve(retr_q, k=k, days=21 if mode != "factcheck" else 30)
    return run_ai(user, mode, q, body.get("conversation_id"), rows, topic=body.get("topic"),
                  effort={"research": "high", "factcheck": "medium"}.get(mode, "low"))


@app.post("/api/ai/article/{aid}", dependencies=[ai_limit])
def ai_article(aid: int, body: dict = Body(...), x_user_id: str = Header(None)):
    user = uid(x_user_id)
    row = db.conn().execute("SELECT * FROM articles WHERE id=?", (aid,)).fetchone()
    if not row:
        raise HTTPException(404, "Article not found")
    action = body.get("action")
    q = ai.QUICK_ACTIONS.get(action) or (body.get("message") or "").strip()
    if not q:
        raise HTTPException(400, "Provide an action or a message")
    if action in ("compare", "background", "consequences", "unanswered") or not action:
        rows = ai.retrieve_same_story(aid, 6)
        extra_rows = ai.retrieve(row["title"] + " " + (row["summary"] or "")[:200], k=6, days=21)
        seen = {r["id"] for r in rows}
        rows += [r for r in extra_rows if r["id"] not in seen]
        rows = rows[:10]
    else:
        rows = ai.retrieve_same_story(aid, 4)
    return run_ai(user, "article", q, body.get("conversation_id"), rows, article_id=aid, effort="low")


@app.post("/api/ai/junior", dependencies=[ai_limit])
def ai_junior(body: dict = Body(...), x_user_id: str = Header(None)):
    user = uid(x_user_id)
    q = (body.get("message") or "").strip()
    if not q or len(q) > 500:
        raise HTTPException(400, "Message is required (max 500 characters)")
    age = body.get("age_band", "9-11")
    if age not in ("6-8", "9-11", "12-14"):
        age = "9-11"
    # Only bring in news when the child is asking about news; general-knowledge questions get no sources.
    newsy = re.search(r"\b(news|today|this week|happen(ed|ing)?|latest|recent|just|new)\b", q, re.I)
    rows = [r for r in ai.retrieve(q, k=8, days=10) if kid_ok(r)][:3] if newsy else []
    return run_ai(user, "junior", q, body.get("conversation_id"), rows, effort="low", age=age)


# ------------------------------------------------------------------ conversations

@app.get("/api/conversations")
def conversations(x_user_id: str = Header(None)):
    user = uid(x_user_id)
    rows = db.conn().execute("SELECT * FROM conversations WHERE user_id=? AND mode!='junior' ORDER BY updated_at DESC LIMIT 100", (user,)).fetchall()
    return [dict(r) for r in rows]


@app.get("/api/conversations/{cid}")
def conversation(cid: int, x_user_id: str = Header(None)):
    user = uid(x_user_id)
    c = db.conn()
    conv = c.execute("SELECT * FROM conversations WHERE id=? AND user_id=?", (cid, user)).fetchone()
    if not conv:
        raise HTTPException(404, "Not found")
    msgs = [dict(m) | {"sources": json.loads(m["sources"])} for m in c.execute("SELECT * FROM messages WHERE conversation_id=? ORDER BY id", (cid,))]
    return {"conversation": dict(conv), "messages": msgs}


@app.patch("/api/conversations/{cid}")
def rename_conversation(cid: int, body: dict = Body(...), x_user_id: str = Header(None)):
    user = uid(x_user_id)
    c = db.conn()
    c.execute("UPDATE conversations SET title=COALESCE(?,title), topic=COALESCE(?,topic) WHERE id=? AND user_id=?",
              ((body.get("title") or "")[:120] or None, (body.get("topic") or "")[:40] or None, cid, user))
    c.commit()
    return {"ok": True}


@app.delete("/api/conversations/{cid}")
def delete_conversation(cid: int, x_user_id: str = Header(None)):
    user = uid(x_user_id)
    c = db.conn()
    if c.execute("SELECT 1 FROM conversations WHERE id=? AND user_id=?", (cid, user)).fetchone():
        c.execute("DELETE FROM messages WHERE conversation_id=?", (cid,))
        c.execute("DELETE FROM conversations WHERE id=?", (cid,))
        c.commit()
    return {"ok": True}


# ------------------------------------------------------------------ user state

@app.get("/api/me")
def me(x_user_id: str = Header(None)):
    user = uid(x_user_id)
    c = db.conn()
    u = c.execute("SELECT * FROM users WHERE id=?", (user,)).fetchone()
    return {"id": user, "display_name": u["display_name"], "prefs": json.loads(u["prefs"]),
            "follows": [dict(r) for r in c.execute("SELECT kind,value FROM follows WHERE user_id=?", (user,))],
            "bookmarks": [r[0] for r in c.execute("SELECT article_id FROM bookmarks WHERE user_id=?", (user,))],
            "unseen_notifications": c.execute("SELECT COUNT(*) FROM notifications WHERE user_id=? AND seen=0", (user,)).fetchone()[0]}


@app.put("/api/me")
def update_me(body: dict = Body(...), x_user_id: str = Header(None)):
    user = uid(x_user_id)
    c = db.conn()
    if "prefs" in body and isinstance(body["prefs"], dict):
        c.execute("UPDATE users SET prefs=? WHERE id=?", (json.dumps(body["prefs"])[:4000], user))
    if "display_name" in body:
        c.execute("UPDATE users SET display_name=? WHERE id=?", ((body["display_name"] or "")[:40] or None, user))
    c.commit()
    return {"ok": True}


@app.post("/api/follow")
def follow(body: dict = Body(...), x_user_id: str = Header(None)):
    user = uid(x_user_id)
    kind, value = body.get("kind"), (body.get("value") or "").strip()
    if kind not in ("country", "category", "topic") or not value or len(value) > 60:
        raise HTTPException(400, "Bad follow")
    if kind == "country" and value not in COUNTRIES:
        raise HTTPException(400, "Unknown country")
    if kind == "category" and value not in CATEGORY_SLUGS:
        raise HTTPException(400, "Unknown category")
    c = db.conn()
    if body.get("on", True):
        c.execute("INSERT OR IGNORE INTO follows(user_id,kind,value,created_at) VALUES(?,?,?,?)", (user, kind, value, int(time.time())))
    else:
        c.execute("DELETE FROM follows WHERE user_id=? AND kind=? AND value=?", (user, kind, value))
    c.commit()
    return {"ok": True}


REACTIONS = ("💡", "😮", "😢", "🔥", "🤔")


@app.post("/api/react/{aid}")
def react(aid: int, body: dict = Body(...), x_user_id: str = Header(None)):
    user = uid(x_user_id)
    emoji = body.get("emoji")
    c = db.conn()
    if emoji not in REACTIONS and emoji is not None:
        raise HTTPException(400, "Unknown reaction")
    if emoji is None:
        c.execute("DELETE FROM reactions WHERE user_id=? AND article_id=?", (user, aid))
    else:
        c.execute("INSERT OR REPLACE INTO reactions(user_id,article_id,emoji,created_at) VALUES(?,?,?,?)", (user, aid, emoji, int(time.time())))
    c.commit()
    return {"counts": {r[0]: r[1] for r in c.execute("SELECT emoji, COUNT(*) FROM reactions WHERE article_id=? GROUP BY emoji", (aid,))}}


@app.get("/api/quiz")
def news_quiz(n: int = 9):
    """A quiz built from this week's real stories. Three round types: guess the country, guess the publisher, which came first."""
    import random
    from .geo import COUNTRIES
    pool = articles(hours=96, need_image=True, limit=150, dedupe=True)
    rnd = random.Random(int(time.time() // 3600))  # same quiz for an hour, new one next hour
    rnd.shuffle(pool)
    qs, used = [], set()

    def mask(a, cc):
        c = COUNTRIES[cc]
        txt = a["title"]
        for t in sorted([c["name"]] + c["aliases"], key=len, reverse=True):
            txt = re.sub(r"(?<![\w-])" + re.escape(t) + r"(?![\w-])", "▒▒▒▒", txt)
        return txt

    geo_pool = [a for a in pool if a["primary_country"] in COUNTRIES and a["primary_country"] not in used]
    seen_c = {a["primary_country"] for a in pool if a["primary_country"] in COUNTRIES}
    pubs = sorted({a["source"] for a in pool})
    for attempt in range(80):
        if len(qs) >= n or len(pool) < 2:
            break
        kind = ("country", "publisher", "order")[attempt % 3]
        if kind == "country" and geo_pool:
            a = geo_pool.pop()
            if a in pool:
                pool.remove(a)
            if a["primary_country"] in used or "▒" not in mask(a, a["primary_country"]):
                continue
            used.add(a["primary_country"])
            opts = rnd.sample([x for x in seen_c if x != a["primary_country"]], min(3, len(seen_c) - 1)) + [a["primary_country"]]
            rnd.shuffle(opts)
            qs.append({"type": "country", "prompt": "Which country is this story about?", "headline": mask(a, a["primary_country"]), "image": a["image"], "article_id": a["id"],
                       "options": [COUNTRIES[o]["name"] for o in opts], "answer": opts.index(a["primary_country"]), "why": f"{a['title']} ({a['source']})"})
        elif kind == "publisher" and pool:
            a = pool.pop()
            others = rnd.sample([p for p in pubs if p != a["source"]], min(3, len(pubs) - 1)) + [a["source"]]
            rnd.shuffle(others)
            qs.append({"type": "publisher", "prompt": "Which publisher ran this headline?", "headline": a["title"], "image": a["image"], "article_id": a["id"],
                       "options": others, "answer": others.index(a["source"]), "why": f"Published by {a['source']} {timeAgo_py(a['published_at'])}."})
        elif kind == "order" and len(pool) >= 2:
            a, b = pool.pop(), pool.pop()
            if abs(a["published_at"] - b["published_at"]) < 1800:
                continue
            qs.append({"type": "order", "prompt": "Which story was published first?", "options": [a["title"], b["title"]], "images": [a["image"], b["image"]],
                       "answer": 0 if a["published_at"] < b["published_at"] else 1, "why": f"{a['source']} {timeAgo_py(a['published_at'])}; {b['source']} {timeAgo_py(b['published_at'])}.",
                       "article_ids": [a["id"], b["id"]]})
    rnd.shuffle(qs)
    return {"questions": qs[:n], "note": "Built from real stories published in the last few days. Country answers come from automatic tagging, so very occasionally one may be arguable."}


def timeAgo_py(ts):
    s = max(0, time.time() - ts)
    return "just now" if s < 90 else f"{int(s // 60)} min ago" if s < 3600 else f"{int(s // 3600)} hours ago" if s < 86400 else f"{int(s // 86400)} days ago"


@app.post("/api/bookmark/{aid}")
def bookmark(aid: int, body: dict = Body(default={}), x_user_id: str = Header(None)):
    user = uid(x_user_id)
    c = db.conn()
    if body.get("on", True):
        c.execute("INSERT OR REPLACE INTO bookmarks(user_id,article_id,created_at,offline) VALUES(?,?,?,?)", (user, aid, int(time.time()), int(bool(body.get("offline")))))
    else:
        c.execute("DELETE FROM bookmarks WHERE user_id=? AND article_id=?", (user, aid))
    c.commit()
    return {"ok": True}


@app.get("/api/bookmarks")
def bookmarks(x_user_id: str = Header(None)):
    user = uid(x_user_id)
    rows = db.conn().execute("SELECT a.* FROM bookmarks b JOIN articles a ON a.id=b.article_id WHERE b.user_id=? ORDER BY b.created_at DESC", (user,)).fetchall()
    return [db.row_to_article(r) for r in rows]


@app.get("/api/history")
def read_history(x_user_id: str = Header(None)):
    user = uid(x_user_id)
    rows = db.conn().execute("""SELECT a.*, MAX(r.read_at) AS last_read FROM reads r JOIN articles a ON a.id=r.article_id
                                WHERE r.user_id=? GROUP BY a.id ORDER BY last_read DESC LIMIT 40""", (user,)).fetchall()
    return [db.row_to_article(r) for r in rows]


@app.delete("/api/history")
def clear_history(x_user_id: str = Header(None)):
    user = uid(x_user_id)
    db.conn().execute("DELETE FROM reads WHERE user_id=?", (user,))
    db.conn().commit()
    return {"ok": True}


@app.get("/api/notifications")
def notifications(x_user_id: str = Header(None), mark_seen: bool = False):
    user = uid(x_user_id)
    c = db.conn()
    rows = [dict(r) for r in c.execute("SELECT * FROM notifications WHERE user_id=? ORDER BY created_at DESC LIMIT 30", (user,))]
    # Breaking: the biggest very recent story, for everyone.
    brk = c.execute("""SELECT cl.id, cl.label, cl.size FROM clusters cl WHERE cl.last_seen>? AND cl.size>=4 ORDER BY cl.size DESC, cl.last_seen DESC LIMIT 2""",
                    (int(time.time()) - 3 * 3600,)).fetchall()
    if mark_seen:
        c.execute("UPDATE notifications SET seen=1 WHERE user_id=?", (user,))
        c.commit()
    return {"items": rows, "breaking": [dict(b) for b in brk]}


@app.get("/api/export")
def export_data(x_user_id: str = Header(None)):
    """Everything WORLDVIEW stores about this user, so they can take it with them."""
    user = uid(x_user_id)
    c = db.conn()
    return {"user": dict(c.execute("SELECT * FROM users WHERE id=?", (user,)).fetchone()),
            "follows": [dict(r) for r in c.execute("SELECT * FROM follows WHERE user_id=?", (user,))],
            "bookmarks": [dict(r) for r in c.execute("SELECT * FROM bookmarks WHERE user_id=?", (user,))],
            "conversations": [dict(r) for r in c.execute("SELECT * FROM conversations WHERE user_id=?", (user,))]}


@app.delete("/api/me")
def delete_me(x_user_id: str = Header(None)):
    user = uid(x_user_id)
    c = db.conn()
    for t in ("follows", "bookmarks", "reads", "notifications"):
        c.execute(f"DELETE FROM {t} WHERE user_id=?", (user,))
    cids = [r[0] for r in c.execute("SELECT id FROM conversations WHERE user_id=?", (user,))]
    for cid in cids:
        c.execute("DELETE FROM messages WHERE conversation_id=?", (cid,))
    c.execute("DELETE FROM conversations WHERE user_id=?", (user,))
    c.execute("DELETE FROM junior_profiles WHERE parent_user_id=?", (user,))
    c.execute("DELETE FROM parent_controls WHERE user_id=?", (user,))
    c.execute("DELETE FROM users WHERE id=?", (user,))
    c.commit()
    return {"ok": True}


# ------------------------------------------------------------------ Junior

def _hash_pin(pin, salt=None):
    salt = salt or secrets.token_hex(8)
    return salt + ":" + hashlib.pbkdf2_hmac("sha256", pin.encode(), salt.encode(), 60000).hex()


def _check_pin(pin, stored):
    salt = stored.split(":")[0]
    return hmac.compare_digest(_hash_pin(pin, salt), stored)


def _parent_ok(user, pin):
    # No parent PIN any more: having completed the parent consent step is enough.
    return bool(db.conn().execute("SELECT 1 FROM parent_controls WHERE user_id=?", (user,)).fetchone())


@app.get("/api/junior/status")
def junior_status(x_user_id: str = Header(None)):
    user = uid(x_user_id)
    c = db.conn()
    pc = c.execute("SELECT consent_at FROM parent_controls WHERE user_id=?", (user,)).fetchone()
    profiles = [{"id": p["id"], "nickname": p["nickname"], "avatar": p["avatar"], "age_band": p["age_band"],
                 "settings": json.loads(p["settings"]), "progress": json.loads(p["progress"])}
                for p in c.execute("SELECT * FROM junior_profiles WHERE parent_user_id=?", (user,))]
    return {"parent_setup": bool(pc), "consent_at": pc["consent_at"] if pc else None, "profiles": profiles}


@app.post("/api/junior/parent")
def junior_parent_setup(body: dict = Body(...), x_user_id: str = Header(None)):
    """A parent or guardian creates a PIN and records consent. Required before any child profile exists."""
    user = uid(x_user_id)
    pin = secrets.token_hex(8)  # PINs were removed; keep the column filled with a random value nobody needs to know
    if not body.get("consent"):
        raise HTTPException(400, "A parent or guardian must confirm consent")
    c = db.conn()
    if c.execute("SELECT 1 FROM parent_controls WHERE user_id=?", (user,)).fetchone():
        raise HTTPException(409, "Already set up")
    c.execute("INSERT INTO parent_controls(user_id,pin_hash,consent_at) VALUES(?,?,?)", (user, _hash_pin(pin), int(time.time())))
    c.commit()
    return {"ok": True}


@app.post("/api/junior/profiles")
def junior_add_profile(body: dict = Body(...), x_user_id: str = Header(None)):
    user = uid(x_user_id)
    if not _parent_ok(user, body.get("pin")):
        raise HTTPException(403, "Parent PIN required")
    nick = (body.get("nickname") or "").strip()[:20]
    age = body.get("age_band")
    if not nick or age not in ("6-8", "9-11", "12-14"):
        raise HTTPException(400, "Nickname and age band required")
    settings = {"daily_minutes": int(body.get("daily_minutes") or 30), "ai_helper": bool(body.get("ai_helper", True)),
                "track_progress": bool(body.get("track_progress", False)), "bedtime_from": body.get("bedtime_from") or "20:00",
                "bedtime_to": body.get("bedtime_to") or "07:00"}
    cur = db.conn().execute("INSERT INTO junior_profiles(parent_user_id,nickname,avatar,age_band,settings,created_at) VALUES(?,?,?,?,?,?)",
                            (user, nick, body.get("avatar") or "🦊", age, json.dumps(settings), int(time.time())))
    db.conn().commit()
    return {"id": cur.lastrowid}


@app.put("/api/junior/profiles/{pid}")
def junior_update_profile(pid: int, body: dict = Body(...), x_user_id: str = Header(None)):
    user = uid(x_user_id)
    if not _parent_ok(user, body.get("pin")):
        raise HTTPException(403, "Parent PIN required")
    c = db.conn()
    p = c.execute("SELECT * FROM junior_profiles WHERE id=? AND parent_user_id=?", (pid, user)).fetchone()
    if not p:
        raise HTTPException(404, "Profile not found")
    s = json.loads(p["settings"])
    for k in ("daily_minutes", "ai_helper", "track_progress", "bedtime_from", "bedtime_to"):
        if k in body:
            s[k] = body[k]
    age = body.get("age_band") if body.get("age_band") in ("6-8", "9-11", "12-14") else p["age_band"]
    prog = p["progress"] if s.get("track_progress") else "{}"
    c.execute("UPDATE junior_profiles SET settings=?, age_band=?, progress=? WHERE id=?", (json.dumps(s), age, prog, pid))
    c.commit()
    return {"ok": True}


@app.delete("/api/junior/profiles/{pid}")
def junior_delete_profile(pid: int, pin: str = Query(""), x_user_id: str = Header(None)):
    user = uid(x_user_id)
    if not _parent_ok(user, pin):
        raise HTTPException(403, "Parent PIN required")
    db.conn().execute("DELETE FROM junior_profiles WHERE id=? AND parent_user_id=?", (pid, user))
    db.conn().commit()
    return {"ok": True}


@app.post("/api/junior/verify")
def junior_verify(body: dict = Body(...), x_user_id: str = Header(None)):
    user = uid(x_user_id)
    return {"ok": _parent_ok(user, body.get("pin"))}


@app.post("/api/junior/progress/{pid}")
def junior_progress(pid: int, body: dict = Body(...), x_user_id: str = Header(None)):
    """Optional: only stored if the parent switched progress tracking on. Stores counts, nothing identifying."""
    user = uid(x_user_id)
    c = db.conn()
    p = c.execute("SELECT * FROM junior_profiles WHERE id=? AND parent_user_id=?", (pid, user)).fetchone()
    if not p or not json.loads(p["settings"]).get("track_progress"):
        return {"ok": False}
    pr = json.loads(p["progress"])
    for k in ("stories_read", "quizzes_done", "quiz_correct", "cards_seen"):
        pr[k] = pr.get(k, 0) + int(body.get(k, 0) or 0)
    c.execute("UPDATE junior_profiles SET progress=? WHERE id=?", (json.dumps(pr), pid))
    c.commit()
    return {"ok": True}


_ADULT_CATS = {"business", "markets", "economics", "politics", "investigations", "opinion", "entertainment", "film-tv"}
_ADULT_WORDS = None


def kid_ok(a):
    """Conservative filter for Junior. Works on dicts or sqlite rows. Errs on the side of excluding."""
    import re
    global _ADULT_WORDS
    if _ADULT_WORDS is None:
        _ADULT_WORDS = re.compile(r"\b(kill\w*|dead|death|die[sd]?|war|attack\w*|shoot\w*|murder\w*|bomb\w*|crash\w*|abuse\w*|rape\w*|terror\w*|missile\w*|massacre|injur\w*|stabb\w*|suicide|overdose|drugs?|cocaine|opioid\w*|gambling|casino|sex\w*|porn\w*|nude|naked|alcohol|beer|wine|cannabis|lawsuit|sued?|trial|prison|jail\w*|arrest\w*|charged|convicted|scandal|spy|espionage|tax(es)?|billion|million|merger|stocks?|shares|investors?|valuation|IPO|tariffs?|sanctions?|election\w*|vote[sd]?|senate|congress|president|prime minister|trump|netanyahu|putin|hamas|gaza|ukraine|israel\w*|iran\w*|hostage\w*|refugee\w*|migrants?|deport\w*|immigra\w*|fraud|cyber ?attack|hack\w*|weapon\w*|gun\w*|nuclear|strike[sd]?|hurricane|earthquake victims|famine|cancer|tumou?r|disease|outbreak|abortion|transgender|fighter|jets?|military|army|soldiers?|troops|defen[cs]e|police|probe|charges?|investigat\w+|regulator|prices?|downed|conflict|crisis|strikes?|ban(ned)?|protest\w*|riot\w*|dispute|fine[sd]?|penalt\w+|resign\w*|fired|sacked|layoffs?|debt|inflation|OpenAI|Anthropic|Musk)\b", re.I)
    cats = set(a["categories"] if isinstance(a["categories"], list) else json.loads(a["categories"] or "[]"))
    if cats & _ADULT_CATS:
        return False
    if a["grim"]:
        return False
    return not _ADULT_WORDS.search(f"{a['title']} {a['summary'] or ''}")


def _junior_story(a, age):
    out = {k: a[k] for k in ("id", "title", "image", "published_at", "source", "url", "categories")}
    out["fun_fact"] = fun_fact_for(a)
    out["vocab"] = vocab_for(a["title"] + " " + (a["summary"] or ""))
    return out


@app.get("/api/junior/home")
def junior_home(age: str = "9-11"):
    common = dict(hours=24 * 8, need_image=True, not_grim=True, limit=40)
    cats = {
        "world-around-us": articles(cats=["world", "culture", "travel"], sources=["BBC News", "Africanews", "The Japan Times", "ABC News (Australia)", "France 24", "NPR"], **common),
        "science": articles(cats=["science"], sources=["ScienceDaily", "Science News", "NASA", "BBC News"], **common),
        "animals-nature": articles(cats=["climate", "science"], text="animals wildlife species bird whale elephant tiger ocean forest coral rescue", **common),
        "space": articles(cats=["space"], **common),
        "technology": articles(cats=["technology", "ai"], sources=["BBC News", "MIT Technology Review"], **common),
        "history": articles(cats=["history"], **common),
        "sports": articles(cats=["sports"], **common),
        "discoveries": articles(cats=["science", "history", "space"], text="discovery discovered scientists found ancient new species fossil", **common),
        "environment": articles(cats=["climate"], **common),
        "good-news": articles(cats=["good-news"], sources=["Good News Network"], **common),
    }
    stories = {k: [_junior_story(a, age) for a in [x for x in v if kid_ok(x)][:6]] for k, v in cats.items()}
    videos = articles(kind="video", sources=["SciShow Kids", "NASA"], limit=8, hours=24 * 120)
    return {"categories": JUNIOR_CATEGORIES, "stories": stories, "cards": daily_cards(), "challenge": weekly_challenge(),
            "videos": [{k: v[k] for k in ("id", "title", "video_id", "image", "source")} for v in videos],
            "map_stories": [_junior_story(a, age) | {"country": a["primary_country"]} for a in
                            articles(hours=24 * 5, need_image=True, not_grim=True, limit=80, cats=["world", "science", "good-news", "climate", "culture", "space"]) if a["primary_country"] and kid_ok(a)][:14]}


@app.get("/api/junior/story/{aid}")
def junior_story(aid: int, age: str = "9-11"):
    c = db.conn()
    r = c.execute("SELECT * FROM articles WHERE id=?", (aid,)).fetchone()
    if not r or not kid_ok(r):
        raise HTTPException(404, "Story not found")
    a = db.row_to_article(r)
    key = f"jr:{aid}:{age}"
    cached = c.execute("SELECT value FROM ai_cache WHERE key=?", (key,)).fetchone()
    data = json.loads(cached[0]) if cached else None
    if not data and ai.available():
        txt = ai.complete(
            f"You write for WORLDVIEW Junior, a news site for children aged {age}. Rewrite the news item in language that age group understands. "
            "Use ONLY facts in the provided headline and summary; do not add facts, numbers or names that are not there. If the summary is thin, keep it short. "
            "If the story is frightening or upsetting, return {\"skip\": true}. Reply with JSON only, no code fences: "
            '{"headline": "friendly headline", "story": ["short paragraph", "short paragraph"], "why_it_matters": "one sentence", "words": [{"word": "hard word", "meaning": "simple meaning"}], "quiz": [{"q": "question", "options": ["a","b","c"], "answer": 0, "why": "short explanation"}]} '
            "Give 2 or 3 quiz questions answerable from the story itself, and up to 3 words.",
            f"Headline: {a['title']}\nSummary: {a['summary']}\nPublisher: {a['source']}", max_tokens=1500)
        try:
            data = json.loads((txt or "").strip().removeprefix("```json").removesuffix("```").strip())
            if data.get("skip"):
                raise HTTPException(404, "Story not suitable for Junior")
            c.execute("INSERT OR REPLACE INTO ai_cache(key,value,created_at) VALUES(?,?,?)", (key, json.dumps(data), int(time.time())))
            c.commit()
        except HTTPException:
            raise
        except Exception:
            data = None
    simplified = bool(data)
    if not data:
        data = {"headline": a["title"], "story": [a["summary"]] if a["summary"] else [], "why_it_matters": None,
                "words": vocab_for(a["title"] + " " + (a["summary"] or "")), "quiz": []}
    return {"id": aid, "image": a["image"], "source": a["source"], "url": a["url"], "published_at": a["published_at"],
            "image_credit": a["source"], "simplified": simplified, "fun_fact": fun_fact_for(a), **data}


# ------------------------------------------------------------------ static

@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/{path:path}")
def spa(path: str):
    if path.startswith("api/"):
        raise HTTPException(404)
    f = os.path.join(STATIC, path)
    if path and os.path.isfile(f):
        return FileResponse(f, headers={"Cache-Control": "no-cache"})
    return FileResponse(os.path.join(STATIC, "index.html"), headers={"Cache-Control": "no-cache"})
