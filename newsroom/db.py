"""SQLite storage. One file: data/newsroom.db (WAL mode so the background
worker and the dashboard can use it at the same time)."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable

from .textutils import utcnow

SCHEMA = """
CREATE TABLE IF NOT EXISTS stories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'general',
    region TEXT NOT NULL DEFAULT 'international',
    language TEXT NOT NULL DEFAULT 'en',
    score INTEGER NOT NULL DEFAULT 0,
    score_breakdown TEXT NOT NULL DEFAULT '{}',
    verification_status TEXT NOT NULL DEFAULT 'single_source',
    verification TEXT NOT NULL DEFAULT '{}',
    source_count INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'new',
    is_sample INTEGER NOT NULL DEFAULT 0,
    alerted INTEGER NOT NULL DEFAULT 0,
    editor_notes TEXT NOT NULL DEFAULT '',
    approved_by TEXT,
    approved_at TEXT,
    approval_checklist TEXT,
    first_seen_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    digested_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_stories_status ON stories(status);
CREATE INDEX IF NOT EXISTS idx_stories_score ON stories(score);

CREATE TABLE IF NOT EXISTS articles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    story_id INTEGER REFERENCES stories(id),
    url TEXT NOT NULL,
    url_hash TEXT NOT NULL UNIQUE,
    source_id TEXT NOT NULL,
    source_name TEXT NOT NULL,
    source_reliability INTEGER NOT NULL DEFAULT 2,
    title TEXT NOT NULL,
    summary TEXT NOT NULL DEFAULT '',
    language TEXT NOT NULL DEFAULT 'en',
    category TEXT NOT NULL DEFAULT 'general',
    region TEXT NOT NULL DEFAULT 'international',
    published_at TEXT,
    fetched_at TEXT NOT NULL,
    is_sample INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_articles_story ON articles(story_id);
CREATE INDEX IF NOT EXISTS idx_articles_fetched ON articles(fetched_at);

CREATE TABLE IF NOT EXISTS content (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    story_id INTEGER NOT NULL REFERENCES stories(id),
    version INTEGER NOT NULL,
    headline TEXT NOT NULL,
    poster_text TEXT NOT NULL,
    summary TEXT NOT NULL,
    caption TEXT NOT NULL,
    hashtags TEXT NOT NULL DEFAULT '[]',
    provider TEXT NOT NULL,
    model TEXT NOT NULL DEFAULT '',
    ai_generated INTEGER NOT NULL DEFAULT 0,
    human_edited INTEGER NOT NULL DEFAULT 0,
    warnings TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_content_story ON content(story_id);

CREATE TABLE IF NOT EXISTS posters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    story_id INTEGER NOT NULL REFERENCES stories(id),
    content_id INTEGER,
    brand_key TEXT NOT NULL,
    template TEXT NOT NULL,
    size TEXT NOT NULL,
    path TEXT NOT NULL,
    is_final INTEGER NOT NULL DEFAULT 0,
    image_credit TEXT NOT NULL DEFAULT '',
    image_is_ai INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS brands (
    key TEXT PRIMARY KEY,
    data TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS telegram_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    story_id INTEGER,
    kind TEXT NOT NULL,
    status TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ai_usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    input_tokens INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    cost_usd REAL NOT NULL DEFAULT 0,
    story_id INTEGER,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS feed_state (
    source_id TEXT PRIMARY KEY,
    etag TEXT,
    last_modified TEXT,
    last_ok_at TEXT,
    last_error TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS digests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    items TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    mode TEXT NOT NULL,
    fetched INTEGER NOT NULL DEFAULT 0,
    new_articles INTEGER NOT NULL DEFAULT 0,
    duplicates INTEGER NOT NULL DEFAULT 0,
    new_stories INTEGER NOT NULL DEFAULT 0,
    alerts INTEGER NOT NULL DEFAULT 0,
    errors TEXT NOT NULL DEFAULT '[]'
);
"""

STORY_COLUMNS = {"title", "category", "region", "language", "score", "score_breakdown", "verification_status",
                 "verification", "source_count", "status", "is_sample", "alerted", "editor_notes",
                 "approved_by", "approved_at", "approval_checklist", "updated_at", "digested_at"}
# Columns added after the first release: (table, column, SQL type). Added automatically to old databases.
MIGRATIONS = [("stories", "digested_at", "TEXT")]
JSON_FIELDS = {"score_breakdown", "verification", "approval_checklist", "hashtags", "warnings", "errors", "data",
               "items"}


def _row(row: sqlite3.Row | None) -> dict | None:
    if row is None:
        return None
    d = dict(row)
    for k in JSON_FIELDS & d.keys():
        if isinstance(d[k], str):
            try:
                d[k] = json.loads(d[k])
            except json.JSONDecodeError:
                pass
    return d


def _now() -> str:
    return utcnow().isoformat()


class Database:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        if str(path) != ":memory:":
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path), timeout=30, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        if str(path) != ":memory:":
            self.conn.execute("PRAGMA journal_mode = WAL")
        self._migrate()
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def _migrate(self) -> None:
        """Add columns that newer versions need to databases created by older versions."""
        for table, column, sql_type in MIGRATIONS:
            cols = {r["name"] for r in self.conn.execute(f"PRAGMA table_info({table})").fetchall()}
            if cols and column not in cols:
                self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {sql_type}")

    def close(self) -> None:
        self.conn.close()

    @contextmanager
    def tx(self):
        try:
            yield self.conn
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise

    def _all(self, sql: str, params: Iterable[Any] = ()) -> list[dict]:
        return [_row(r) for r in self.conn.execute(sql, tuple(params)).fetchall()]

    def _one(self, sql: str, params: Iterable[Any] = ()) -> dict | None:
        return _row(self.conn.execute(sql, tuple(params)).fetchone())

    # ------------------------------------------------------------ articles --
    def article_exists(self, url_hash: str) -> bool:
        return self.conn.execute("SELECT 1 FROM articles WHERE url_hash=?", (url_hash,)).fetchone() is not None

    def insert_article(self, a: dict) -> int:
        with self.tx() as c:
            cur = c.execute(
                """INSERT INTO articles (story_id, url, url_hash, source_id, source_name,
                   source_reliability, title, summary, language, category, region,
                   published_at, fetched_at, is_sample)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (a.get("story_id"), a["url"], a["url_hash"], a["source_id"], a["source_name"],
                 a.get("source_reliability", 2), a["title"], a.get("summary", ""),
                 a.get("language", "en"), a.get("category", "general"),
                 a.get("region", "international"), a.get("published_at"),
                 a.get("fetched_at") or _now(), int(bool(a.get("is_sample")))),
            )
            return cur.lastrowid

    def story_articles(self, story_id: int) -> list[dict]:
        return self._all(
            "SELECT * FROM articles WHERE story_id=? ORDER BY COALESCE(published_at, fetched_at)",
            (story_id,))

    def recent_articles(self, since_iso: str) -> list[dict]:
        return self._all("SELECT * FROM articles WHERE fetched_at >= ? OR published_at >= ?",
                         (since_iso, since_iso))

    # ------------------------------------------------------------- stories --
    def create_story(self, s: dict) -> int:
        now = _now()
        with self.tx() as c:
            cur = c.execute(
                """INSERT INTO stories (title, category, region, language, is_sample,
                   first_seen_at, updated_at) VALUES (?,?,?,?,?,?,?)""",
                (s["title"], s.get("category", "general"), s.get("region", "international"),
                 s.get("language", "en"), int(bool(s.get("is_sample"))), now, now),
            )
            return cur.lastrowid

    def update_story(self, story_id: int, **fields) -> None:
        if not fields:
            return
        unknown = set(fields) - STORY_COLUMNS
        if unknown:
            raise ValueError(f"Unknown story fields: {unknown}")
        fields["updated_at"] = _now()
        cols, vals = [], []
        for k, v in fields.items():
            if k in JSON_FIELDS and not isinstance(v, str) and v is not None:
                v = json.dumps(v, ensure_ascii=False)
            cols.append(f"{k}=?")
            vals.append(v)
        with self.tx() as c:
            c.execute(f"UPDATE stories SET {', '.join(cols)} WHERE id=?", (*vals, story_id))

    def get_story(self, story_id: int) -> dict | None:
        return self._one("SELECT * FROM stories WHERE id=?", (story_id,))

    def list_stories(self, status: str | list[str] | None = None, min_score: int = 0,
                     category: str | None = None, region: str | None = None,
                     verification: str | None = None, limit: int = 200) -> list[dict]:
        sql, params = "SELECT * FROM stories WHERE score >= ?", [min_score]
        if status:
            statuses = [status] if isinstance(status, str) else list(status)
            sql += f" AND status IN ({','.join('?' * len(statuses))})"
            params += statuses
        if category:
            sql += " AND category=?"
            params.append(category)
        if region:
            sql += " AND region=?"
            params.append(region)
        if verification:
            sql += " AND verification_status=?"
            params.append(verification)
        sql += " ORDER BY score DESC, updated_at DESC LIMIT ?"
        params.append(limit)
        return self._all(sql, params)

    def story_counts(self) -> dict[str, int]:
        rows = self.conn.execute("SELECT status, COUNT(*) n FROM stories GROUP BY status").fetchall()
        return {r["status"]: r["n"] for r in rows}

    # ------------------------------------------------------------- content --
    def add_content(self, story_id: int, c: dict) -> int:
        version = (self.conn.execute("SELECT COALESCE(MAX(version),0) FROM content WHERE story_id=?",
                                     (story_id,)).fetchone()[0]) + 1
        with self.tx() as conn:
            cur = conn.execute(
                """INSERT INTO content (story_id, version, headline, poster_text, summary, caption,
                   hashtags, provider, model, ai_generated, human_edited, warnings, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (story_id, version, c["headline"], c["poster_text"], c["summary"], c["caption"],
                 json.dumps(c.get("hashtags", []), ensure_ascii=False), c.get("provider", "manual"),
                 c.get("model", ""), int(bool(c.get("ai_generated"))), int(bool(c.get("human_edited"))),
                 json.dumps(c.get("warnings", []), ensure_ascii=False), _now()),
            )
            return cur.lastrowid

    def latest_content(self, story_id: int) -> dict | None:
        return self._one("SELECT * FROM content WHERE story_id=? ORDER BY version DESC LIMIT 1", (story_id,))

    def content_history(self, story_id: int) -> list[dict]:
        return self._all("SELECT * FROM content WHERE story_id=? ORDER BY version DESC", (story_id,))

    # ------------------------------------------------------------- posters --
    def add_poster(self, p: dict) -> int:
        with self.tx() as c:
            cur = c.execute(
                """INSERT INTO posters (story_id, content_id, brand_key, template, size, path,
                   is_final, image_credit, image_is_ai, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (p["story_id"], p.get("content_id"), p["brand_key"], p["template"], p["size"],
                 p["path"], int(bool(p.get("is_final"))), p.get("image_credit", ""),
                 int(bool(p.get("image_is_ai"))), _now()),
            )
            return cur.lastrowid

    def story_posters(self, story_id: int, final_only: bool = False) -> list[dict]:
        sql = "SELECT * FROM posters WHERE story_id=?"
        if final_only:
            sql += " AND is_final=1"
        return self._all(sql + " ORDER BY id DESC", (story_id,))

    # -------------------------------------------------------------- brands --
    def get_brand(self, key: str) -> dict | None:
        row = self._one("SELECT * FROM brands WHERE key=?", (key,))
        return row["data"] if row else None

    def save_brand(self, key: str, data: dict) -> None:
        with self.tx() as c:
            c.execute(
                "INSERT INTO brands (key, data, updated_at) VALUES (?,?,?) "
                "ON CONFLICT(key) DO UPDATE SET data=excluded.data, updated_at=excluded.updated_at",
                (key, json.dumps(data, ensure_ascii=False), _now()),
            )

    def list_brand_keys(self) -> list[str]:
        return [r["key"] for r in self.conn.execute("SELECT key FROM brands ORDER BY key").fetchall()]

    # ------------------------------------------------------------ telegram --
    def log_telegram(self, kind: str, status: str, detail: str = "", story_id: int | None = None) -> None:
        with self.tx() as c:
            c.execute("INSERT INTO telegram_log (story_id, kind, status, detail, created_at) VALUES (?,?,?,?,?)",
                      (story_id, kind, status, detail[:2000], _now()))

    def telegram_log(self, limit: int = 50) -> list[dict]:
        return self._all("SELECT * FROM telegram_log ORDER BY id DESC LIMIT ?", (limit,))

    # ----------------------------------------------------------- AI usage --
    def record_ai_usage(self, provider: str, model: str, input_tokens: int, output_tokens: int,
                        cost_usd: float, story_id: int | None = None) -> None:
        with self.tx() as c:
            c.execute(
                "INSERT INTO ai_usage (provider, model, input_tokens, output_tokens, cost_usd, story_id, created_at)"
                " VALUES (?,?,?,?,?,?,?)",
                (provider, model, input_tokens, output_tokens, cost_usd, story_id, _now()))

    def ai_spend_since(self, since_iso: str) -> tuple[float, int]:
        row = self.conn.execute(
            "SELECT COALESCE(SUM(cost_usd),0), COUNT(*) FROM ai_usage WHERE created_at >= ? AND provider != 'mock'",
            (since_iso,)).fetchone()
        return float(row[0]), int(row[1])

    # ---------------------------------------------------------- feed state --
    def get_feed_state(self, source_id: str) -> dict | None:
        return self._one("SELECT * FROM feed_state WHERE source_id=?", (source_id,))

    def save_feed_state(self, source_id: str, **fields) -> None:
        current = self.get_feed_state(source_id) or {}
        current.update(fields)
        with self.tx() as c:
            c.execute(
                """INSERT INTO feed_state (source_id, etag, last_modified, last_ok_at, last_error, updated_at)
                   VALUES (?,?,?,?,?,?) ON CONFLICT(source_id) DO UPDATE SET etag=excluded.etag,
                   last_modified=excluded.last_modified, last_ok_at=excluded.last_ok_at,
                   last_error=excluded.last_error, updated_at=excluded.updated_at""",
                (source_id, current.get("etag"), current.get("last_modified"), current.get("last_ok_at"),
                 current.get("last_error"), _now()))

    def all_feed_states(self) -> list[dict]:
        return self._all("SELECT * FROM feed_state ORDER BY source_id")

    # ------------------------------------------------------------- digests --
    def stories_for_digest(self, min_score: int, limit: int) -> list[dict]:
        """Not-yet-bulletined stories: West Bengal first, then India, then the world (score within each)."""
        return self._all(
            "SELECT * FROM stories WHERE digested_at IS NULL AND status != 'rejected' AND score >= ? "
            "ORDER BY CASE region WHEN 'west_bengal' THEN 0 WHEN 'india' THEN 1 ELSE 2 END, "
            "score DESC, first_seen_at DESC LIMIT ?", (min_score, limit))

    def mark_digested(self, story_ids: list[int]) -> None:
        now = _now()
        with self.tx() as c:
            c.executemany("UPDATE stories SET digested_at=? WHERE id=?", [(now, i) for i in story_ids])

    def add_digest(self, items: list[dict], status: str, detail: str = "") -> int:
        with self.tx() as c:
            return c.execute("INSERT INTO digests (created_at, items, status, detail) VALUES (?,?,?,?)",
                             (_now(), json.dumps(items, ensure_ascii=False), status, detail[:2000])).lastrowid

    def recent_digests(self, limit: int = 20) -> list[dict]:
        return self._all("SELECT * FROM digests ORDER BY id DESC LIMIT ?", (limit,))

    # ---------------------------------------------------------------- runs --
    def start_run(self, mode: str) -> int:
        with self.tx() as c:
            return c.execute("INSERT INTO runs (started_at, mode) VALUES (?,?)", (_now(), mode)).lastrowid

    def finish_run(self, run_id: int, **stats) -> None:
        stats["finished_at"] = _now()
        if "errors" in stats:
            stats["errors"] = json.dumps(stats["errors"], ensure_ascii=False)
        cols = ", ".join(f"{k}=?" for k in stats)
        with self.tx() as c:
            c.execute(f"UPDATE runs SET {cols} WHERE id=?", (*stats.values(), run_id))

    def recent_runs(self, limit: int = 20) -> list[dict]:
        return self._all("SELECT * FROM runs ORDER BY id DESC LIMIT ?", (limit,))
