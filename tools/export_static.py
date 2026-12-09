"""Builds the STATIC edition of WORLDVIEW into ./dist (free hosting on GitHub Pages / Cloudflare Pages).

It runs the real server code once, saves every page's API answer as a JSON file, and copies the website.
In the browser, static/js/static-mode.js answers /api/* calls from these files, so the site needs no server.
Usage: python tools/export_static.py [--no-ingest] [--out dist]
"""
import argparse
import asyncio
import json
import re
import os
import re
import shutil
import sys
import time
from urllib.parse import parse_qsl, urlsplit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("WORLDVIEW_DB", os.path.join(ROOT, "data", "worldview.db"))

from fastapi.testclient import TestClient  # noqa: E402

from server import db, ingest  # noqa: E402
from server import main as M  # noqa: E402
from server.geo import COUNTRIES, REGIONS  # noqa: E402


def key(url):
    """Must match staticKey() in static/js/static-mode.js."""
    u = urlsplit(url)
    path = re.sub(r"^/api/", "", u.path)
    q = sorted(parse_qsl(u.query, keep_blank_values=True))
    s = path + ("?" + "&".join(f"{k}={v}" for k, v in q) if q else "")
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")[:120]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-ingest", action="store_true")
    ap.add_argument("--out", default=os.path.join(ROOT, "dist"))
    ap.add_argument("--articles", type=int, default=1100, help="how many recent articles get full story pages")
    a = ap.parse_args()
    t0 = time.time()
    db.init()
    if not a.no_ingest:
        print("ingesting…")
        print(asyncio.run(ingest.run_once()))
    out = a.out
    if os.path.exists(out):
        shutil.rmtree(out)
    shutil.copytree(os.path.join(ROOT, "static"), out)
    data = os.path.join(out, "data")
    os.makedirs(data)
    client = TestClient(M.app)
    H = {"X-User-Id": "static-export-0000"}
    n_ok = n_bad = 0

    def save(url, name=None):
        nonlocal n_ok, n_bad
        r = client.get(url, headers=H)
        if r.status_code != 200:
            n_bad += 1
            return None
        with open(os.path.join(data, (name or key(url)) + ".json"), "w") as f:
            f.write(r.text)
        n_ok += 1
        return r.json()

    for u in ["/api/meta", "/api/home", "/api/live", "/api/quiz", "/api/publishers", "/api/map", "/api/map?category=",
              "/api/junior/home?age=6-8", "/api/junior/home?age=9-11", "/api/junior/home?age=12-14"]:
        save(u)
    for slug, _, _ in M.CATEGORIES:
        save(f"/api/category/{slug}")
        for cat_page in range(0, 3):
            save(f"/api/articles?category={slug}&limit=12&offset={cat_page * 12}")
    for cat in ("world", "politics", "business", "economics", "climate", "health", "science", "technology", "sports"):
        save(f"/api/map?category={cat}")
    for slug in REGIONS:
        save(f"/api/region/{slug}")
    since = int(time.time()) - 7 * 86400
    c = db.conn()
    have = {r[0] for r in c.execute("SELECT DISTINCT primary_country FROM articles WHERE published_at>? AND primary_country IS NOT NULL", (since,))}
    for code in COUNTRIES:
        if code in have:
            save(f"/api/country/{code}")
    live = client.get("/api/live", headers=H).json()
    for s in (live.get("stories") or live.get("items") or []):
        if isinstance(s, dict) and s.get("id"):
            save(f"/api/live/{s['id']}")
    # article pages + multi-publisher story blocks for the most recent articles
    rows = c.execute("SELECT id FROM articles WHERE kind='article' AND is_video=0 ORDER BY published_at DESC LIMIT ?", (a.articles,)).fetchall()
    ids = [r[0] for r in rows]
    # also anything the home page and junior pages link to
    for aid in ids:
        save(f"/api/article/{aid}")
        save(f"/api/article/{aid}/story")
    for age in ("6-8", "9-11", "12-14"):
        jh = client.get(f"/api/junior/home?age={age}", headers=H).json()
        for aid in re.findall(r'"id":\s*(\d+)', json.dumps(jh))[:25]:
            save(f"/api/junior/story/{aid}?age={age}")
    # compact article list: powers lists, search and the built-in quick answers in the browser
    cols = "id,title,summary,source,url,image,published_at,categories,countries,primary_country,cluster_id,kind,grim,is_video,video_id"
    have_cols = {r[1] for r in c.execute("pragma table_info(articles)")}
    cols = ",".join(x for x in cols.split(",") if x in have_cols)
    cards = []
    for r in c.execute(f"SELECT {cols}, COALESCE((SELECT size FROM clusters WHERE id=articles.cluster_id),1) AS cluster_size FROM articles "
                       "WHERE published_at>? ORDER BY published_at DESC LIMIT 4500", (int(time.time()) - 5 * 86400,)):
        d = dict(r)
        d["categories"] = json.loads(d.get("categories") or "[]")
        d["countries"] = json.loads(d.get("countries") or "[]")
        d["grim"] = bool(d.get("grim"))
        d["summary"] = (d.get("summary") or "")[:320]
        cards.append(d)
    with open(os.path.join(data, "articles.json"), "w") as f:
        json.dump(cards, f, separators=(",", ":"), ensure_ascii=False)
    with open(os.path.join(data, "build.json"), "w") as f:
        json.dump({"built_at": int(time.time()), "articles": len(cards), "stories": len(ids)}, f)
    # switch the site into static mode
    idx = os.path.join(out, "index.html")
    html = open(idx).read()
    base = os.environ.get("WV_BASE", "").rstrip("/")   # e.g. "/WORLDVIEW" when served from a project site
    html = html.replace('<script type="module"', f'<script>window.WV_BASE="{base}"</script>\n<script src="/js/static-mode.js"></script>\n<script type="module"', 1)
    if base:
        html = re.sub(r'(href|src|content)="/(?!/)', lambda m: f'{m.group(1)}="{base}/', html)
        mp = os.path.join(out, "manifest.json")
        m = open(mp).read().replace('"/', '"' + base + '/')
        open(mp, "w").write(m)
    open(idx, "w").write(html)
    open(os.path.join(out, "404.html"), "w").write(html)   # Pages serves this for unknown paths, so deep links still open the app
    shutil.copy(os.path.join(out, "icon-192.png"), os.path.join(out, "favicon.ico"))
    open(os.path.join(out, ".nojekyll"), "w").close()
    size = sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(out) for f in fs) / 1048576
    print(f"static edition: {n_ok} data files ({n_bad} skipped), {len(cards)} cards, {size:.1f} MB, {time.time() - t0:.0f}s -> {out}")


if __name__ == "__main__":
    main()
