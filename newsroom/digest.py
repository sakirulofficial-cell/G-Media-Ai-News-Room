"""5-minute update bulletin ("আপডেট বুলেটিন").

After every monitoring cycle, all NEW stories at/above DIGEST_MIN_SCORE are collected into ONE short
Bengali bulletin: title, where it is happening, a short description and the source link + time.
It goes to the internal Telegram group (dry-run by default) and is shown on the dashboard.

The bulletin is an internal DRAFT for the editorial team — not for publishing as-is.
Each story appears in a bulletin only once.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime

from .ai import get_provider
from .ai.mock import TemplateProvider
from .categorize import CATEGORY_LABELS_BN, place_label_bn
from .content import WorkflowError, generate_content, primary_article
from .dedup import strip_tracking
from .telegram import MAX_TEXT, TelegramNotifier, esc
from .textutils import bn_datetime, first_sentences, to_bn_digits, utcnow
from .verification import STATUS_ICONS, STATUS_LABELS_BN

log = logging.getLogger(__name__)
SHORT_DESCRIPTION_CHARS = 200
URGENT_SCORE = 80
FOOTER = "⚠️ খসড়া আপডেট — প্রকাশের আগে মূল সূত্রে যাচাই ও ড্যাশবোর্ডে অনুমোদন প্রয়োজন।"


@dataclass
class DigestResult:
    items: list[dict] = field(default_factory=list)
    messages: list[str] = field(default_factory=list)
    status: str = "empty"          # empty | sent | dry_run | error
    error: str = ""


def _provider(settings, db):
    """Bulletins use the free template provider unless paid AI is explicitly allowed for them."""
    if settings.digest_use_ai and settings.paid_ai_allowed:
        return get_provider(settings, db)
    return TemplateProvider()


def build_item(settings, db, story: dict, provider) -> dict:
    """Title + short description for one story (re-uses existing content if the editor made any)."""
    content = db.latest_content(story["id"])
    if content is None:
        try:
            generate_content(settings, db, story["id"], provider=provider, mark_draft=False)
        except WorkflowError as exc:  # e.g. AI budget reached -> fall back to free template
            log.warning("Bulletin AI text failed for story %s: %s", story["id"], exc)
            generate_content(settings, db, story["id"], provider=TemplateProvider(), mark_draft=False)
        content = db.latest_content(story["id"])
    articles = db.story_articles(story["id"])
    main = primary_article(articles)
    text = " ".join(f"{a['title']} {a.get('summary', '')}" for a in articles)
    return {
        "story_id": story["id"],
        "title": content["headline"],
        "short": first_sentences(content["summary"], SHORT_DESCRIPTION_CHARS),
        "place": place_label_bn(text, story["region"]),
        "category": CATEGORY_LABELS_BN.get(story["category"], ""),
        "score": story["score"],
        "urgent": story["score"] >= URGENT_SCORE,
        "verification": story["verification_status"],
        "source_count": story["source_count"],
        "source_name": main["source_name"],
        "source_url": strip_tracking(main["url"]),
        "published_at": main.get("published_at"),
        "is_sample": bool(story["is_sample"]),
        "needs_translation": content["headline"].startswith("[অনুবাদ"),
    }


def _item_text(n: int, item: dict, tz: str) -> str:
    status = item["verification"]
    lines = [
        f"{'🔥' if item['urgent'] else '🔹'} <b>{to_bn_digits(n)}. {esc(item['title'])}</b>",
        f"📍 {esc(item['place'])} · 🏷️ {esc(item['category'])} · ⭐ {to_bn_digits(item['score'])}/১০০",
        esc(item["short"]),
        f"{STATUS_ICONS.get(status, '')} {STATUS_LABELS_BN.get(status, status)}"
        + (f" · {to_bn_digits(item['source_count'])}টি সূত্র" if item["source_count"] > 1 else ""),
        f"🔗 <a href=\"{esc(item['source_url'])}\">{esc(item['source_name'])}</a> — "
        f"{bn_datetime(item['published_at'], tz)}",
    ]
    return "\n".join(lines)


def format_messages(items: list[dict], tz: str, test_mode: bool, now: datetime | None = None) -> list[str]:
    """Telegram-ready HTML messages (split so each stays under Telegram's 4096-character limit)."""
    head = []
    if test_mode or any(i["is_sample"] for i in items):
        head.append("🧪 <b>[টেস্ট / নমুনা — প্রকাশযোগ্য নয়]</b>")
    head.append(f"🗞️ <b>G Media আপডেট</b> — {bn_datetime(now or utcnow(), tz)}")
    head.append(f"নতুন গুরুত্বপূর্ণ খবর: {to_bn_digits(len(items))}টি")
    header = "\n".join(head)
    messages, current = [], header
    for n, item in enumerate(items, 1):
        block = _item_text(n, item, tz)
        if len(current) + len(block) + len(FOOTER) + 4 > MAX_TEXT:
            messages.append(current)
            current = "🗞️ <b>G Media আপডেট (চলছে)</b>"
        current += "\n\n" + block
    messages.append(current + "\n\n" + FOOTER)
    return messages


def format_plain(items: list[dict], tz: str, created_at=None) -> str:
    """Plain-text version (no HTML) for copying into notes or chat apps."""
    out = [f"G Media আপডেট — {bn_datetime(created_at or utcnow(), tz)}"]
    if any(i["is_sample"] for i in items):
        out.append("[টেস্ট / নমুনা — প্রকাশযোগ্য নয়]")
    for n, i in enumerate(items, 1):
        out.append(f"\n{to_bn_digits(n)}. {i['title']}\n📍 {i['place']} · {i['category']}\n{i['short']}\n"
                   f"সূত্র: {i['source_name']} — {bn_datetime(i['published_at'], tz)}\n{i['source_url']}")
    out.append("\n" + FOOTER)
    return "\n".join(out)


def run_digest(settings, db, notifier: TelegramNotifier | None = None, now: datetime | None = None) -> DigestResult:
    result = DigestResult()
    stories = db.stories_for_digest(settings.digest_min_score, settings.digest_max_items)
    if not stories:
        return result  # nothing new and important: stay quiet, no empty message
    provider = _provider(settings, db)
    result.items = [build_item(settings, db, s, provider) for s in stories]
    result.messages = format_messages(result.items, settings.timezone, settings.is_test_mode, now)
    notifier = notifier or TelegramNotifier(settings, db)
    result.status = "sent"
    for message in result.messages:
        res = notifier.send_message(message, kind="digest")
        if not res.get("ok"):
            result.status, result.error = "error", res.get("error", "")
            break
        if res.get("dry_run"):
            result.status = "dry_run"
    db.add_digest(result.items, result.status, result.error)
    db.mark_digested([s["id"] for s in stories])  # each story is bulletined once, even if Telegram failed
    return result
