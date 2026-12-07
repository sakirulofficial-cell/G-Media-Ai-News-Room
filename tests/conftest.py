import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from newsroom.config import Settings  # noqa: E402
from newsroom.db import Database  # noqa: E402

NOW = datetime(2026, 12, 7, 6, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    """Tests must never pick up real keys or switch to live mode from the environment."""
    for var in ("APP_MODE", "NEWS_SOURCE_MODE", "ALLOW_PAID_API", "AI_PROVIDER", "ANTHROPIC_API_KEY",
                "TELEGRAM_ENABLED", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "DASHBOARD_PASSWORD", "DATA_DIR"):
        monkeypatch.delenv(var, raising=False)


@pytest.fixture
def settings(tmp_path):
    s = Settings(data_dir=tmp_path / "data")
    s.ensure_dirs()
    return s


@pytest.fixture
def db(settings):
    database = Database(settings.db_path)
    yield database
    database.close()


def article(title, source="Src A", rel=2, url=None, summary="", minutes_ago=30, lang="bn", sample=False):
    from datetime import timedelta
    return {
        "title": title, "source_name": source, "source_reliability": rel,
        "url": url or f"https://example.com/{abs(hash((title, source)))}", "summary": summary,
        "published_at": (NOW - timedelta(minutes=minutes_ago)).isoformat(), "language": lang,
        "is_sample": sample,
    }
