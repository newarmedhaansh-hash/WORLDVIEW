"""Fetches publisher feeds, normalises items, classifies, geotags and clusters them."""
import asyncio
import os
import calendar
import html
import json
import logging
import re
import time
from collections import Counter

import feedparser
import httpx

from . import db
from .feeds import FEEDS, OPEN_LICENSE, classify, is_grim
from .geo import detect_countries, title_order

log = logging.getLogger("worldview.ingest")
UA = "Mozilla/5.0 (compatible; WORLDVIEW-reader/1.0; +https://localhost)"
VIDEO_URL = re.compile(r"(/videos?/|/watch|/av/|/shorts/|/podcasts?/|/audio/|youtube\.com|/live-video)", re.I)
_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"\s+")
_IMG_IN_HTML = re.compile(r"<img[^>]+src=[\"']([^\"']+)[\"']", re.I)
_OG = re.compile(r"<meta[^>]+(?:property|name)=[\"'](?:og:image|twitter:image)[\"'][^>]*content=[\"']([^\"']+)[\"']|<meta[^>]+content=[\"']([^\"']+)[\"'][^>]*(?:property|name)=[\"'](?:og:image|twitter:image)[\"']", re.I)

STOP = set("""a an the and or but of to in on at for from by with as is are was were be been being has have had it its this that these those
after before over under into about amid against says say said new will would could may might can not no more than who what why how when where
which while up down out off his her their our your they them he she we you i us also just first last year years week day days amid via
one two three four five six seven eight nine ten million billion per cent percent news live latest update updates report reports""".split())


def clean(text, limit=None):
    t = html.unescape(_WS.sub(" ", _TAG.sub(" ", text or ""))).strip()
    if limit and len(t) > limit:
        t = t[:limit].rsplit(" ", 1)[0] + "…"
    return t


from html.parser import HTMLParser

_OK_TAGS = {"p", "h2", "h3", "h4", "ul", "ol", "li", "blockquote", "em", "strong", "i", "b", "a", "figure", "figcaption", "img", "br", "hr"}
_DROP_WITH_CONTENT = {"script", "style", "iframe", "noscript", "form", "object", "embed", "svg", "button", "template"}


class _Clean(HTMLParser):
    """Allow-list HTML sanitiser: keeps text structure, links and https images; drops everything else."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in _DROP_WITH_CONTENT:
            self.skip += 1
            return
        if self.skip or tag not in _OK_TAGS:
            return
        a = dict(attrs)
        if tag == "a":
            h = a.get("href") or ""
            self.out.append(f'<a href="{html.escape(h)}" target="_blank" rel="noopener noreferrer">' if h.startswith(("http://", "https://")) else "<span>")
            self._a_ok = h.startswith(("http://", "https://"))
        elif tag == "img":
            src = a.get("src") or ""
            w, h = str(a.get("width", "")), str(a.get("height", ""))
            if src.startswith("https://") and not (w == "1" or h == "1") and "counter." not in src and "pixel" not in src:
                self.out.append(f'<img src="{html.escape(src)}" alt="{html.escape(a.get("alt") or "")}" loading="lazy" referrerpolicy="no-referrer">')
        elif tag in ("br", "hr"):
            self.out.append(f"<{tag}>")
        else:
            self.out.append(f"<{tag}>")

    def handle_endtag(self, tag):
        if tag in _DROP_WITH_CONTENT:
            self.skip = max(0, self.skip - 1)
            return
        if self.skip or tag not in _OK_TAGS or tag in ("img", "br", "hr"):
            return
        if tag == "a":
            self.out.append("</a>" if getattr(self, "_a_ok", True) else "</span>")
        else:
            self.out.append(f"</{tag}>")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(html.escape(data))


def sanitize_html(raw):
    c = _Clean()
    try:
        c.feed(raw or "")
    except Exception:
        return ""
    return "".join(c.out).strip()


def upgrade_image(url):
    if not url:
        return url
    # BBC thumbnails are tiny; their image service serves larger renditions on the same path.
    url = re.sub(r"(ichef\.bbci\.co\.uk/(?:ace/standard|news))/\d+/", r"\1/1024/", url)
    url = url.replace("http://", "https://", 1) if url.startswith("http://") else url
    return url


def pick_image(e):
    best, best_w = None, -1
    for key in ("media_content", "media_thumbnail"):
        for m in e.get(key, []) or []:
            u = m.get("url")
            if not u or (m.get("medium") and m.get("medium") != "image") or u.endswith((".mp4", ".mp3")):
                continue
            try:
                w = int(m.get("width") or 0)
            except ValueError:
                w = 0
            if w > best_w:
                best, best_w = u, w
    if not best:
        for enc in e.get("enclosures", []) or []:
            if (enc.get("type") or "").startswith("image") and enc.get("href"):
                best = enc["href"]
                break
    if not best:
        for c in (e.get("content") or []) + [{"value": e.get("summary", "")}]:
            m = _IMG_IN_HTML.search(c.get("value") or "")
            if m and not m.group(1).endswith((".gif",)) and "feedburner" not in m.group(1):
                best = m.group(1)
                break
    return upgrade_image(best)


def to_ts(e):
    for k in ("published_parsed", "updated_parsed"):
        if e.get(k):
            return int(calendar.timegm(e[k]))
    return int(time.time())


NOT_MODIFIED = object()
_VALID = {}   # url -> (etag, last_modified): lets a feed that hasn't changed answer "304" instead of resending everything


async def fetch_feed(client, feed):
    publisher, url, cats, region, kind = feed
    try:
        h = {}
        etag, lm = _VALID.get(url, (None, None))
        if etag:
            h["If-None-Match"] = etag
        if lm:
            h["If-Modified-Since"] = lm
        try:
            r = await client.get(url, timeout=25, headers=h)
        except Exception:
            await asyncio.sleep(1.5)   # one retry: a busy cycle sometimes times out a healthy feed
            r = await client.get(url, timeout=25, headers=h)
        if r.status_code == 304:
            return feed, NOT_MODIFIED
        if r.status_code == 200 and (r.headers.get("etag") or r.headers.get("last-modified")):
            _VALID[url] = (r.headers.get("etag"), r.headers.get("last-modified"))
        if r.status_code != 200:
            log.warning("feed %s -> %s", url, r.status_code)
            return feed, None
        return feed, feedparser.parse(r.content)
    except Exception as ex:  # network errors shouldn't stop the cycle
        log.warning("feed %s failed: %s", url, ex)
        return feed, None


def normalise(feed, parsed):
    publisher, url, cats, region, kind = feed
    out = []
    now = int(time.time())
    for e in parsed.entries[:60]:
        link = e.get("link")
        title = clean(e.get("title"))
        if not link or not title:
            continue
        summary = clean(e.get("summary") or e.get("description") or "", 700)
        if summary.lower().startswith(title.lower()[:40]) and len(summary) < len(title) + 10:
            summary = ""
        pub = min(to_ts(e), now)
        upd = int(calendar.timegm(e["updated_parsed"])) if e.get("updated_parsed") else None
        author = clean(e.get("author") or "") or None
        if author and len(author) > 80:
            author = None
        video_id = e.get("yt_videoid") if kind == "video" else None
        full_text = lic = lic_url = None
        if publisher in OPEN_LICENSE and kind == "article":
            body = max(((c.get("value") or "") for c in (e.get("content") or [])), key=len, default="")
            clean_body = sanitize_html(body)
            if len(re.sub(r"<[^>]+>", "", clean_body)) > 600:
                full_text, (lic, lic_url) = clean_body, OPEN_LICENSE[publisher]
        categories = [c for c in classify(title, summary, link, cats) if c != "junior"] if "junior" not in cats else ["junior"]
        hits = detect_countries(title, summary)
        countries = [iso for iso, _ in hits[:4]]
        lead = [iso for iso in title_order(title) if iso in countries]
        if lead:   # the country named first in the headline leads, e.g. "Tanzania woos Algerian investors" is about Tanzania
            countries = [lead[0]] + [c for c in countries if c != lead[0]]
        if region and region not in countries:
            countries.append(region) if countries else countries.insert(0, region)
        out.append({
            "url": link, "kind": kind, "title": title, "summary": summary, "source": publisher,
            "author": author, "image": pick_image(e), "published_at": pub,
            "updated_at": upd if upd and upd > pub + 60 else None, "fetched_at": now,
            "categories": json.dumps(sorted(set(categories), key=categories.index)),
            "countries": json.dumps(countries), "primary_country": countries[0] if countries else None,
            "video_id": video_id, "grim": int(is_grim(f"{title} {summary}")),
            "full_text": full_text, "license": lic, "license_url": lic_url, "is_video": int(kind == "article" and bool(VIDEO_URL.search(link))),
        })
    return out


def store(items):
    c = db.conn()
    new = 0
    for it in items:
        cur = c.execute(
            """INSERT INTO articles(url,kind,title,summary,source,author,image,published_at,updated_at,fetched_at,categories,countries,primary_country,video_id,grim,full_text,license,license_url,is_video)
               VALUES(:url,:kind,:title,:summary,:source,:author,:image,:published_at,:updated_at,:fetched_at,:categories,:countries,:primary_country,:video_id,:grim,:full_text,:license,:license_url,:is_video)
               ON CONFLICT(url) DO UPDATE SET
                 title=excluded.title, summary=COALESCE(NULLIF(excluded.summary,''), articles.summary),
                 image=COALESCE(excluded.image, articles.image),
                 full_text=COALESCE(excluded.full_text, articles.full_text), license=COALESCE(excluded.license, articles.license), license_url=COALESCE(excluded.license_url, articles.license_url), updated_at=COALESCE(excluded.updated_at, articles.updated_at),
                 categories=CASE WHEN length(excluded.categories) > length(articles.categories) THEN excluded.categories ELSE articles.categories END""",
            it,
        )
        if cur.rowcount and c.total_changes:
            new += 1
    c.commit()
    return new


async def backfill_images(limit=60):
    """For recent articles whose feed had no image, read the publisher's own og:image share preview."""
    c = db.conn()
    rows = c.execute(
        "SELECT id,url FROM articles WHERE image IS NULL AND kind='article' AND published_at > ? ORDER BY published_at DESC LIMIT ?",
        (int(time.time()) - 3 * 86400, limit),
    ).fetchall()
    if not rows:
        return 0
    sem = asyncio.Semaphore(8)
    found = 0

    async def one(client, rid, url):
        nonlocal found
        async with sem:
            try:
                r = await client.get(url, timeout=12)
                m = _OG.search(r.text[:200000]) if r.status_code == 200 else None
                img = upgrade_image(html.unescape(m.group(1) or m.group(2))) if m else ""
            except Exception:
                img = ""
            # Empty string marks "looked, nothing usable" so we don't retry forever.
            c.execute("UPDATE articles SET image=? WHERE id=?", (img or "", rid))
            if img:
                found += 1

    async with httpx.AsyncClient(headers={"User-Agent": UA}, follow_redirects=True) as client:
        await asyncio.gather(*(one(client, r["id"], r["url"]) for r in rows))
    c.commit()
    return found


def tokens(text):
    words = re.findall(r"[A-Za-z][A-Za-z'\-]+", text or "")
    out = set()
    for w in words:
        lw = w.lower().strip("'-")
        if len(lw) < 3 or lw in STOP:
            continue
        if lw.endswith("s") and len(lw) > 4:
            lw = lw[:-1]
        out.add(lw)
    return out


def recluster(hours=48):
    """Group articles that cover the same story (across publishers) with a union-find over title overlap."""
    c = db.conn()
    since = int(time.time()) - hours * 3600
    rows = c.execute("SELECT id,title,summary,source,published_at FROM articles WHERE kind='article' AND published_at>? ORDER BY published_at", (since,)).fetchall()
    toks = [(r["id"], tokens(r["title"]), tokens(r["title"] + " " + (r["summary"] or "")[:220]), r) for r in rows]
    parent = {r[0]: r[0] for r in toks}
    sizes = {}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    # Inverted index keeps this near-linear.
    index = {}
    for i, (_, tt, _, _) in enumerate(toks):
        for t in tt:
            index.setdefault(t, []).append(i)
    for i, (aid, tt, full, _) in enumerate(toks):
        cand = Counter()
        for t in tt:
            for j in index.get(t, []):
                if j > i:
                    cand[j] += 1
        for j, shared_title in cand.items():
            if shared_title < 2:
                continue
            bid, tt2, full2, _ = toks[j]
            inter = len(full & full2)
            jac = inter / max(1, len(full | full2))
            tj = shared_title / max(1, min(len(tt), len(tt2)))
            if (shared_title >= 3 and tj >= 0.55) or (inter >= 6 and jac >= 0.3):
                ra, rb = find(aid), find(bid)
                # Cap group size so one loosely related pair can't chain a whole news cycle together.
                if ra != rb and sizes.get(ra, 1) + sizes.get(rb, 1) <= 10:
                    parent[ra] = rb
                    sizes[rb] = sizes.get(ra, 1) + sizes.get(rb, 1)

    groups = {}
    for aid, _, _, r in toks:
        groups.setdefault(find(aid), []).append(r)
    c.execute("DELETE FROM clusters")
    c.execute("UPDATE articles SET cluster_id=NULL WHERE published_at>?", (since,))
    for root, members in groups.items():
        if len(members) < 2:
            continue
        members.sort(key=lambda r: r["published_at"])
        label = members[-1]["title"]
        c.execute("INSERT INTO clusters(id,label,first_seen,last_seen,size) VALUES(?,?,?,?,?)",
                  (root, label, members[0]["published_at"], members[-1]["published_at"], len({m["source"] for m in members})))
        c.executemany("UPDATE articles SET cluster_id=? WHERE id=?", [(root, m["id"]) for m in members])
    c.commit()


def prune(days=30):
    c = db.conn()
    c.execute("""DELETE FROM articles WHERE published_at < ? AND id NOT IN (SELECT article_id FROM bookmarks)""",
              (int(time.time()) - days * 86400,))
    c.commit()


def make_notifications(new_since):
    """Notify users about new stories matching what they follow."""
    c = db.conn()
    follows = c.execute("SELECT user_id, kind, value FROM follows").fetchall()
    if not follows:
        return
    fresh = c.execute("SELECT id,title,source,countries,categories,summary FROM articles WHERE fetched_at>=? AND kind='article'", (new_since,)).fetchall()
    for f in follows:
        for a in fresh:
            match = False
            if f["kind"] == "country":
                match = f["value"] in json.loads(a["countries"])
            elif f["kind"] == "category":
                match = f["value"] in json.loads(a["categories"])
            elif f["kind"] == "topic":
                match = f["value"].lower() in (a["title"] + " " + (a["summary"] or "")).lower()
            if match:
                exists = c.execute("SELECT 1 FROM notifications WHERE user_id=? AND article_id=?", (f["user_id"], a["id"])).fetchone()
                if not exists:
                    c.execute("INSERT INTO notifications(user_id,article_id,title,body,created_at) VALUES(?,?,?,?,?)",
                              (f["user_id"], a["id"], f"Following: {f['value']}", a["title"], int(time.time())))
    c.commit()


def _process(results):
    """CPU/DB heavy part: runs in a worker thread so the website stays responsive while an update happens."""
    total = ok = 0
    for feed, parsed in results:
        if parsed is None:
            continue
        ok += 1
        if parsed is NOT_MODIFIED:
            continue
        total += store(normalise(feed, parsed))
    return ok, total


async def run_once():
    started = int(time.time())
    sem = asyncio.Semaphore(40)

    async def one(client, f):
        async with sem:
            return await fetch_feed(client, f)

    async with httpx.AsyncClient(headers={"User-Agent": UA, "Accept": "application/rss+xml, application/xml, text/xml, */*"},
                                 follow_redirects=True, http2=False) as client:
        results = await asyncio.gather(*(one(client, f) for f in FEEDS))
    ok, total = await asyncio.to_thread(_process, results)
    imgs = await backfill_images() if total else 0

    def finish():
        if total:
            recluster()
        prune(int(os.environ.get("WORLDVIEW_KEEP_DAYS", "30")))
        if total:
            make_notifications(started)
    await asyncio.to_thread(finish)
    db.meta_set("last_ingest", int(time.time()))
    log.info("ingest: %d/%d feeds ok, %d rows touched, %d images backfilled, %ds", ok, len(FEEDS), total, imgs, int(time.time()) - started)
    return {"feeds_ok": ok, "feeds_total": len(FEEDS), "rows": total, "images": imgs}


async def loop(interval=600):
    while True:
        try:
            await run_once()
        except Exception:
            log.exception("ingest cycle failed")
        await asyncio.sleep(interval)
