"""One monitoring cycle: fetch -> de-duplicate -> cluster -> verify -> score -> alert."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from .categorize import detect_category, detect_region
from .db import Database
from .dedup import find_matching_story, url_hash
from .digest import run_digest
from .fetcher import fetch_all
from .priorities import load_priorities, refine
from .scoring import score_story
from .telegram import TelegramNotifier, format_alert
from .textutils import utcnow
from .verification import verify_story

log = logging.getLogger(__name__)


@dataclass
class RunReport:
    fetched: int = 0
    new_articles: int = 0
    duplicates: int = 0
    new_stories: int = 0
    updated_stories: int = 0
    alerts: int = 0
    digest_items: int = 0
    errors: list[str] = field(default_factory=list)

    def summary_bn(self) -> str:
        return (f"সংগৃহীত {self.fetched}টি, নতুন {self.new_articles}টি, ডুপ্লিকেট {self.duplicates}টি, "
                f"নতুন খবর {self.new_stories}টি, আপডেট {self.updated_stories}টি, অ্যালার্ট {self.alerts}টি, "
                f"বুলেটিনে {self.digest_items}টি"
                + (f", ত্রুটি {len(self.errors)}টি" if self.errors else ""))


def refresh_story(db: Database, story_id: int, now: datetime | None = None, settings=None) -> dict:
    """Recompute verification + score for a story from all its articles."""
    story = db.get_story(story_id)
    articles = db.story_articles(story_id)
    result = verify_story(articles, now)
    score, breakdown = score_story(story, articles, result.status, now, load_priorities(settings))
    db.update_story(story_id, verification_status=result.status, verification=result.to_dict(),
                    score=score, score_breakdown=breakdown, source_count=result.source_count)
    return db.get_story(story_id)


def run_cycle(settings, db: Database, now: datetime | None = None, notifier: TelegramNotifier | None = None) -> RunReport:
    now = now or utcnow()
    report = RunReport()
    mode = f"{settings.app_mode}/{settings.news_source_mode}"
    run_id = db.start_run(mode)
    try:
        fetched = fetch_all(settings, db, now)
        report.errors += fetched.errors
        report.fetched = len(fetched.articles)

        window_start = (now - timedelta(hours=settings.max_article_age_hours)).isoformat()
        candidates = db.recent_articles(window_start)
        touched_new, touched_existing = set(), set()
        priorities = load_priorities(settings)

        for raw in fetched.articles:
            h = url_hash(raw.url)
            if db.article_exists(h):
                report.duplicates += 1
                continue
            text = f"{raw.title} {raw.summary}"
            category = detect_category(text, raw.category_hint)
            region = detect_region(text, raw.region_hint)
            category, region = refine(text, category, region, priorities)  # WB leaders/politics first
            story_id, _sim = find_matching_story(raw.title, raw.language, candidates, settings.duplicate_threshold)
            if story_id is None:
                story_id = db.create_story({"title": raw.title, "category": category, "region": region,
                                            "language": raw.language, "is_sample": raw.is_sample})
                touched_new.add(story_id)
                report.new_stories += 1
            elif story_id not in touched_new:
                touched_existing.add(story_id)
            article = {
                "story_id": story_id, "url": raw.url,
                "url_hash": h, "source_id": raw.source_id, "source_name": raw.source_name,
                "source_reliability": raw.source_reliability, "title": raw.title, "summary": raw.summary,
                "language": raw.language, "category": category, "region": region,
                "published_at": raw.published_at, "fetched_at": now.isoformat(), "is_sample": raw.is_sample,
            }
            db.insert_article(article)
            candidates.append(article)
            report.new_articles += 1

        report.updated_stories = len(touched_existing)
        notifier = notifier or TelegramNotifier(settings, db)
        for story_id in touched_new | touched_existing:
            story = refresh_story(db, story_id, now, settings)
            if story["status"] == "rejected" or settings.digest_enabled:
                continue  # with the bulletin on, stories are announced there instead (no duplicates)
            if not story["alerted"] and story["score"] >= settings.alert_min_score:
                text = format_alert(story, db.story_articles(story_id), settings.timezone, settings.is_test_mode)
                res = notifier.send_message(text, kind="alert", story_id=story_id)
                if res.get("ok"):
                    db.update_story(story_id, alerted=1)
                    report.alerts += 1
                else:
                    report.errors.append(f"Telegram: {res.get('error')}")
        if settings.digest_enabled:
            digest = run_digest(settings, db, notifier, now)
            report.digest_items = len(digest.items)
            if digest.status == "error":
                report.errors.append(f"Telegram বুলেটিন: {digest.error}")
    except Exception as exc:
        log.exception("Cycle failed")
        report.errors.append(f"{type(exc).__name__}: {exc}")
    finally:
        db.finish_run(run_id, fetched=report.fetched, new_articles=report.new_articles,
                      duplicates=report.duplicates, new_stories=report.new_stories, alerts=report.alerts,
                      errors=report.errors)
    log.info("Cycle done: %s", report.summary_bn())
    return report
