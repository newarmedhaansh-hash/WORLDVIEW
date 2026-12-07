import json
import os
import sqlite3
import threading

DB_PATH = os.environ.get("WORLDVIEW_DB", os.path.join(os.path.dirname(__file__), "..", "data", "worldview.db"))
_local = threading.local()

SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS articles (
  id INTEGER PRIMARY KEY,
  url TEXT UNIQUE NOT NULL,
  kind TEXT NOT NULL DEFAULT 'article',          -- article | video
  title TEXT NOT NULL,
  summary TEXT,
  source TEXT NOT NULL,
  author TEXT,
  image TEXT,
  image_credit TEXT,
  published_at INTEGER NOT NULL,
  updated_at INTEGER,
  fetched_at INTEGER NOT NULL,
  categories TEXT NOT NULL DEFAULT '[]',
  countries TEXT NOT NULL DEFAULT '[]',          -- ISO2 codes, most relevant first
  primary_country TEXT,
  cluster_id INTEGER,
  video_id TEXT,
  views INTEGER NOT NULL DEFAULT 0,
  grim INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_articles_pub ON articles(published_at DESC);
CREATE INDEX IF NOT EXISTS idx_articles_cluster ON articles(cluster_id);
CREATE INDEX IF NOT EXISTS idx_articles_country ON articles(primary_country);
CREATE VIRTUAL TABLE IF NOT EXISTS articles_fts USING fts5(title, summary, source, content='articles', content_rowid='id', tokenize='porter unicode61');
CREATE TRIGGER IF NOT EXISTS articles_ai AFTER INSERT ON articles BEGIN
  INSERT INTO articles_fts(rowid, title, summary, source) VALUES (new.id, new.title, new.summary, new.source);
END;
CREATE TRIGGER IF NOT EXISTS articles_ad AFTER DELETE ON articles BEGIN
  INSERT INTO articles_fts(articles_fts, rowid, title, summary, source) VALUES('delete', old.id, old.title, old.summary, old.source);
END;
CREATE TRIGGER IF NOT EXISTS articles_au AFTER UPDATE OF title, summary ON articles BEGIN
  INSERT INTO articles_fts(articles_fts, rowid, title, summary, source) VALUES('delete', old.id, old.title, old.summary, old.source);
  INSERT INTO articles_fts(rowid, title, summary, source) VALUES (new.id, new.title, new.summary, new.source);
END;

CREATE TABLE IF NOT EXISTS clusters (
  id INTEGER PRIMARY KEY,
  label TEXT,
  first_seen INTEGER,
  last_seen INTEGER,
  size INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS users (
  id TEXT PRIMARY KEY,
  created_at INTEGER NOT NULL,
  display_name TEXT,
  prefs TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS follows (
  user_id TEXT NOT NULL, kind TEXT NOT NULL, value TEXT NOT NULL, created_at INTEGER,
  PRIMARY KEY (user_id, kind, value)
);
CREATE TABLE IF NOT EXISTS bookmarks (
  user_id TEXT NOT NULL, article_id INTEGER NOT NULL, created_at INTEGER, offline INTEGER DEFAULT 0,
  PRIMARY KEY (user_id, article_id)
);
CREATE TABLE IF NOT EXISTS reads (
  user_id TEXT NOT NULL, article_id INTEGER NOT NULL, read_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_reads_user ON reads(user_id, read_at DESC);
CREATE TABLE IF NOT EXISTS notifications (
  id INTEGER PRIMARY KEY, user_id TEXT, article_id INTEGER, title TEXT, body TEXT, created_at INTEGER, seen INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS conversations (
  id INTEGER PRIMARY KEY,
  user_id TEXT NOT NULL,
  title TEXT,
  topic TEXT,
  mode TEXT NOT NULL DEFAULT 'chat',     -- chat | research | factcheck | article | junior
  article_id INTEGER,
  created_at INTEGER, updated_at INTEGER
);
CREATE TABLE IF NOT EXISTS messages (
  id INTEGER PRIMARY KEY,
  conversation_id INTEGER NOT NULL,
  role TEXT NOT NULL,
  content TEXT NOT NULL,
  sources TEXT NOT NULL DEFAULT '[]',
  created_at INTEGER
);

CREATE TABLE IF NOT EXISTS ai_cache (
  key TEXT PRIMARY KEY, value TEXT NOT NULL, created_at INTEGER
);

CREATE TABLE IF NOT EXISTS junior_profiles (
  id INTEGER PRIMARY KEY,
  parent_user_id TEXT NOT NULL,
  nickname TEXT NOT NULL,          -- no real names required
  avatar TEXT,
  age_band TEXT NOT NULL,          -- '6-8' | '9-11' | '12-14'
  settings TEXT NOT NULL DEFAULT '{}',
  progress TEXT NOT NULL DEFAULT '{}',
  created_at INTEGER
);
CREATE TABLE IF NOT EXISTS parent_controls (
  user_id TEXT PRIMARY KEY,
  pin_hash TEXT,
  consent_at INTEGER
);
CREATE TABLE IF NOT EXISTS reactions (
  user_id TEXT NOT NULL, article_id INTEGER NOT NULL, emoji TEXT NOT NULL, created_at INTEGER,
  PRIMARY KEY (user_id, article_id)
);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
"""


def conn():
    c = getattr(_local, "conn", None)
    if c is None:
        os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
        c = sqlite3.connect(DB_PATH, timeout=30, check_same_thread=False)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        _local.conn = c
    return c


def init():
    conn().executescript(SCHEMA)
    cols = {r[1] for r in conn().execute("PRAGMA table_info(articles)")}
    for col in ("full_text TEXT", "license TEXT", "license_url TEXT", "is_video INTEGER NOT NULL DEFAULT 0"):
        if col.split()[0] not in cols:
            conn().execute(f"ALTER TABLE articles ADD COLUMN {col}")
    # Backfill: flag stories whose link is really a video/audio page (same rule the ingester uses).
    from .ingest import VIDEO_URL
    rows = conn().execute("SELECT id, url FROM articles WHERE kind='article'").fetchall()
    conn().executemany("UPDATE articles SET is_video=? WHERE id=?", [(int(bool(VIDEO_URL.search(r["url"]))), r["id"]) for r in rows])
    conn().commit()


def row_to_article(r, full=False):
    if r is None:
        return None
    d = dict(r)
    d["categories"] = json.loads(d.get("categories") or "[]")
    d["countries"] = json.loads(d.get("countries") or "[]")
    d["grim"] = bool(d.get("grim"))
    d["has_full"] = bool(d.get("full_text"))
    if not full:
        d.pop("fetched_at", None)
        d.pop("full_text", None)
    return d


def meta_get(key, default=None):
    r = conn().execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return r[0] if r else default


def meta_set(key, value):
    conn().execute("INSERT INTO meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, str(value)))
    conn().commit()
