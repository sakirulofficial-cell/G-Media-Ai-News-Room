"""News fetching: sample data (test mode) or RSS feeds (free, no API key).

Polite fetching: conditional GET (ETag / Last-Modified), timeouts, a clear
User-Agent, and per-source error isolation (one broken feed never stops the
others).
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

from .config import SAMPLE_DATA_FILE, Settings
from .textutils import is_bengali, strip_html, utcnow

log = logging.getLogger(__name__)
USER_AGENT = "GMediaNewsroomMonitor/0.1 (+editorial monitoring; human-reviewed)"
MAX_ITEMS_PER_FEED = 30


@dataclass
class Source:
    id: str
    name: str
    url: str
    reliability: int = 2          # 1 = official/public broadcaster, 2 = established outlet, 3 = aggregator/other
    language: str = "en"
    region_hint: str | None = None
    category_hint: str | None = None
    enabled: bool = True


@dataclass
class RawArticle:
    source_id: str
    source_name: str
    source_reliability: int
    url: str
    title: str
    summary: str
    language: str
    published_at: str | None
    region_hint: str | None = None
    category_hint: str | None = None
    is_sample: bool = False


@dataclass
class FetchResult:
    articles: list[RawArticle] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def load_sources(path: Path) -> list[Source]:
    import yaml  # local import keeps module importable without PyYAML for tests of other parts

    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    out = []
    for item in data.get("sources", []):
        out.append(Source(
            id=item["id"], name=item["name"], url=item["url"],
            reliability=int(item.get("reliability", 2)), language=item.get("language", "en"),
            region_hint=item.get("region"), category_hint=item.get("category"),
            enabled=bool(item.get("enabled", True)),
        ))
    return out


# ------------------------------------------------------------- sample data --
def load_sample_articles(now: datetime | None = None, path: Path = SAMPLE_DATA_FILE) -> list[RawArticle]:
    """Sample items are fictional and clearly marked. Their timestamps are
    relative to *now* so the demo always looks fresh."""
    now = now or utcnow()
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out = []
    for item in data["items"]:
        published = now - timedelta(minutes=int(item.get("minutes_ago", 30)))
        out.append(RawArticle(
            source_id=item["source_id"], source_name=item["source_name"],
            source_reliability=int(item.get("reliability", 2)), url=item["url"], title=item["title"],
            summary=item.get("summary", ""), language=item.get("language") or ("bn" if is_bengali(item["title"]) else "en"),
            published_at=published.isoformat(), region_hint=item.get("region"),
            category_hint=item.get("category"), is_sample=True,
        ))
    return out


# -------------------------------------------------------------------- RSS --
def _entry_time(entry) -> str | None:
    for key in ("published_parsed", "updated_parsed"):
        t = entry.get(key)
        if t:
            return datetime(*t[:6], tzinfo=timezone.utc).isoformat()
    return None


def fetch_feed(source: Source, db=None, session: requests.Session | None = None,
               timeout: int = 20) -> list[RawArticle]:
    import feedparser

    http = session or requests
    headers = {"User-Agent": USER_AGENT}
    state = db.get_feed_state(source.id) if db else None
    if state:
        if state.get("etag"):
            headers["If-None-Match"] = state["etag"]
        if state.get("last_modified"):
            headers["If-Modified-Since"] = state["last_modified"]
    resp = http.get(source.url, headers=headers, timeout=timeout)
    if resp.status_code == 304:
        return []
    resp.raise_for_status()
    feed = feedparser.parse(resp.content)
    if db:
        db.save_feed_state(source.id, etag=resp.headers.get("ETag"),
                           last_modified=resp.headers.get("Last-Modified"),
                           last_ok_at=utcnow().isoformat(), last_error=None)
    out = []
    for entry in feed.entries[:MAX_ITEMS_PER_FEED]:
        title = strip_html(entry.get("title", ""))
        link = entry.get("link", "")
        if not title or not link:
            continue
        out.append(RawArticle(
            source_id=source.id, source_name=source.name, source_reliability=source.reliability,
            url=link, title=title, summary=strip_html(entry.get("summary", ""))[:1500],
            language="bn" if is_bengali(title) else source.language,
            published_at=_entry_time(entry), region_hint=source.region_hint,
            category_hint=source.category_hint,
        ))
    return out


def fetch_all(settings: Settings, db=None, now: datetime | None = None) -> FetchResult:
    result = FetchResult()
    if settings.news_source_mode != "rss":
        result.articles = load_sample_articles(now)
        return result

    sources = [s for s in load_sources(settings.sources_file) if s.enabled]
    cutoff = (now or utcnow()) - timedelta(hours=settings.max_article_age_hours)
    with requests.Session() as session:
        for src in sources:
            try:
                for art in fetch_feed(src, db, session):
                    published = datetime.fromisoformat(art.published_at) if art.published_at else None
                    if published and published < cutoff:
                        continue
                    result.articles.append(art)
            except Exception as exc:  # one bad feed must not stop the rest
                msg = f"{src.name}: {type(exc).__name__}: {str(exc)[:200]}"
                log.warning("Feed failed — %s", msg)
                result.errors.append(msg)
                if db:
                    db.save_feed_state(src.id, last_error=msg)
    return result
