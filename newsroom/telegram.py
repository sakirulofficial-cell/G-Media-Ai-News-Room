"""Telegram notifications (Telegram Bot API).

Telegram is used only as an INTERNAL channel to the editorial team (alerts,
draft posters, approved packages). It never publishes to social media.

Dry-run mode: if TELEGRAM_ENABLED is false or the token/chat id is missing,
messages are only written to the log table (status = "dry_run").
"""
from __future__ import annotations

import html
import logging
from pathlib import Path

import requests

from .categorize import CATEGORY_LABELS_BN, REGION_LABELS_BN
from .scoring import priority_label_bn
from .security import scrub
from .textutils import bn_datetime, to_bn_digits
from .verification import STATUS_ICONS, STATUS_LABELS_BN

log = logging.getLogger(__name__)
API = "https://api.telegram.org/bot{token}/{method}"
MAX_TEXT = 4096
MAX_CAPTION = 1024


def esc(text: str) -> str:
    return html.escape(text or "", quote=False)


class TelegramNotifier:
    def __init__(self, settings, db, session: requests.Session | None = None):
        self.settings = settings
        self.db = db
        self.http = session or requests

    @property
    def live(self) -> bool:
        return self.settings.telegram_live

    def _call(self, method: str, kind: str, story_id: int | None, data: dict, files: dict | None = None) -> dict:
        preview = (data.get("text") or data.get("caption") or "")[:300]
        if not self.live:
            self.db.log_telegram(kind, "dry_run", preview, story_id)
            return {"ok": True, "dry_run": True}
        token = self.settings.telegram_bot_token
        try:
            resp = self.http.post(API.format(token=token, method=method),
                                  data={"chat_id": self.settings.telegram_chat_id, **data},
                                  files=files, timeout=30)
            body = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
            if resp.status_code != 200 or not body.get("ok"):
                err = body.get("description") or f"HTTP {resp.status_code}"
                self.db.log_telegram(kind, "error", scrub(err, token), story_id)
                return {"ok": False, "error": scrub(err, token)}
            self.db.log_telegram(kind, "sent", preview, story_id)
            return {"ok": True, "dry_run": False}
        except Exception as exc:  # network errors etc. — never leak the token
            err = scrub(f"{type(exc).__name__}: {exc}", token)
            log.warning("Telegram send failed: %s", err)
            self.db.log_telegram(kind, "error", err, story_id)
            return {"ok": False, "error": err}

    def send_message(self, text: str, kind: str = "message", story_id: int | None = None) -> dict:
        return self._call("sendMessage", kind, story_id,
                          {"text": text[:MAX_TEXT], "parse_mode": "HTML", "disable_web_page_preview": "true"})

    def send_photo(self, path: str | Path, caption: str, kind: str = "poster", story_id: int | None = None) -> dict:
        with open(path, "rb") as fh:
            return self._call("sendPhoto", kind, story_id, {"caption": caption[:MAX_CAPTION], "parse_mode": "HTML"},
                              files={"photo": (Path(path).name, fh, "image/png")} if self.live else None)

    def send_document(self, path: str | Path, caption: str, kind: str = "package", story_id: int | None = None) -> dict:
        with open(path, "rb") as fh:
            return self._call("sendDocument", kind, story_id, {"caption": caption[:MAX_CAPTION], "parse_mode": "HTML"},
                              files={"document": (Path(path).name, fh)} if self.live else None)

    def send_test(self) -> dict:
        mode = "টেস্ট মোড" if self.settings.is_test_mode else "লাইভ মোড"
        return self.send_message(f"✅ G Media AI Newsroom — টেলিগ্রাম সংযোগ ঠিক আছে ({mode})।", kind="test")


# ---------------------------------------------------------------- format ----
def format_alert(story: dict, articles: list[dict], tz: str = "Asia/Kolkata", test_mode: bool = True) -> str:
    v = story.get("verification") or {}
    status = story.get("verification_status", "single_source")
    lines = []
    if test_mode or story.get("is_sample"):
        lines.append("🧪 <b>[টেস্ট / নমুনা — প্রকাশযোগ্য নয়]</b>")
    lines += [
        f"🔔 <b>নতুন খবর</b> — {priority_label_bn(story['score'])} "
        f"(স্কোর {to_bn_digits(story['score'])}/১০০)",
        "",
        f"<b>{esc(story['title'])}</b>",
        "",
        f"🏷️ {CATEGORY_LABELS_BN.get(story['category'], '')} | {REGION_LABELS_BN.get(story['region'], '')}",
        f"{STATUS_ICONS.get(status, '')} যাচাই: {STATUS_LABELS_BN.get(status, status)}",
    ]
    high = [f for f in v.get("fact_flags", []) + v.get("policy_flags", []) if f.get("severity") == "high"]
    for f in high[:3]:
        lines.append(f"🔴 {esc(f['message_bn'])}")
    lines.append("")
    lines.append("📎 সূত্র:")
    for a in articles[:5]:
        lines.append(f"• <a href=\"{esc(a['url'])}\">{esc(a['source_name'])}</a> — "
                     f"{bn_datetime(a.get('published_at'), tz)}")
    lines.append("")
    lines.append("⚠️ প্রকাশের আগে ড্যাশবোর্ডে যাচাই ও অনুমোদন প্রয়োজন।")
    return "\n".join(lines)
