"""Application settings.

All settings come from environment variables (optionally loaded from a local
``.env`` file). Secrets such as API keys are NEVER stored in the database or
written to logs. Safe defaults: test mode, sample data, no paid APIs, Telegram
in dry-run mode.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:  # python-dotenv is optional at runtime
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = PROJECT_ROOT / "assets"
FONTS_DIR = ASSETS_DIR / "fonts"
CONFIG_DIR = PROJECT_ROOT / "config"
SAMPLE_DATA_FILE = PROJECT_ROOT / "sample_data" / "sample_news.json"


def _bool(value: str | None, default: bool = False) -> bool:
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on", "হ্যাঁ"}


def _float(value: str | None, default: float) -> float:
    try:
        return float(value) if value not in (None, "") else default
    except ValueError:
        return default


def _int(value: str | None, default: int) -> int:
    try:
        return int(value) if value not in (None, "") else default
    except ValueError:
        return default


@dataclass
class Settings:
    # --- Modes ---------------------------------------------------------
    app_mode: str = "test"              # "test" or "live"
    news_source_mode: str = "sample"    # "sample" or "rss"
    fetch_interval_minutes: int = 5
    max_article_age_hours: int = 48
    timezone: str = "Asia/Kolkata"

    # --- Storage -------------------------------------------------------
    data_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "data")
    sources_file: Path = field(default_factory=lambda: CONFIG_DIR / "sources.yaml")

    # --- Editorial -----------------------------------------------------
    duplicate_threshold: float = 0.55
    alert_min_score: int = 70

    # --- 5-minute update bulletin ----------------------------------------
    digest_enabled: bool = True         # send one bulletin per cycle with all new important stories
    digest_min_score: int = 50          # stories at/above this score go into the bulletin
    digest_max_items: int = 10
    digest_national_slots: int = 3      # places kept for national/international news (West Bengal fills the rest)
    digest_use_ai: bool = False         # PAID: write bulletin items with AI (needs paid AI enabled too)

    # --- AI provider & cost controls -------------------------------------
    ai_provider: str = "mock"           # "mock" (free, offline) or "anthropic"
    ai_model: str = "claude-opus-5-5"
    ai_effort: str = "low"
    allow_paid_api: bool = False
    ai_daily_budget_usd: float = 1.00
    ai_monthly_budget_usd: float = 10.00
    ai_max_calls_per_day: int = 50
    ai_max_output_tokens: int = 2000
    anthropic_api_key: str = field(default="", repr=False)

    # --- Telegram --------------------------------------------------------
    telegram_enabled: bool = False
    telegram_bot_token: str = field(default="", repr=False)
    telegram_chat_id: str = ""

    # --- Dashboard -------------------------------------------------------
    dashboard_password: str = field(default="", repr=False)

    # ------------------------------------------------------------------
    @property
    def db_path(self) -> Path:
        return self.data_dir / "newsroom.db"

    @property
    def posters_dir(self) -> Path:
        return self.data_dir / "posters"

    @property
    def brands_dir(self) -> Path:
        return self.data_dir / "brands"

    @property
    def user_fonts_dir(self) -> Path:
        return self.data_dir / "fonts"

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"

    @property
    def is_test_mode(self) -> bool:
        return self.app_mode != "live"

    @property
    def paid_ai_allowed(self) -> bool:
        """Paid AI calls need ALL of: live mode, explicit opt-in and a key."""
        return (
            not self.is_test_mode
            and self.allow_paid_api
            and self.ai_provider != "mock"
            and bool(self.anthropic_api_key)
        )

    @property
    def telegram_live(self) -> bool:
        return self.telegram_enabled and bool(self.telegram_bot_token) and bool(self.telegram_chat_id)

    def ensure_dirs(self) -> None:
        for d in (self.data_dir, self.posters_dir, self.brands_dir,
                  self.user_fonts_dir, self.uploads_dir, self.logs_dir):
            d.mkdir(parents=True, exist_ok=True)


def load_settings(env_file: str | os.PathLike | None = None, **overrides) -> Settings:
    """Build Settings from environment variables (+ optional .env file)."""
    if load_dotenv is not None:
        load_dotenv(env_file or PROJECT_ROOT / ".env", override=False)
    e = os.environ.get
    s = Settings(
        app_mode=(e("APP_MODE") or "test").strip().lower(),
        news_source_mode=(e("NEWS_SOURCE_MODE") or "sample").strip().lower(),
        fetch_interval_minutes=max(1, _int(e("FETCH_INTERVAL_MINUTES"), 5)),
        max_article_age_hours=_int(e("MAX_ARTICLE_AGE_HOURS"), 48),
        timezone=e("TIMEZONE") or "Asia/Kolkata",
        data_dir=Path(e("DATA_DIR")) if e("DATA_DIR") else PROJECT_ROOT / "data",
        sources_file=Path(e("SOURCES_FILE")) if e("SOURCES_FILE") else CONFIG_DIR / "sources.yaml",
        duplicate_threshold=_float(e("DUPLICATE_THRESHOLD"), 0.55),
        alert_min_score=_int(e("TELEGRAM_ALERT_MIN_SCORE"), 70),
        digest_enabled=_bool(e("DIGEST_ENABLED"), True),
        digest_min_score=_int(e("DIGEST_MIN_SCORE"), 50),
        digest_max_items=max(1, _int(e("DIGEST_MAX_ITEMS"), 10)),
        digest_national_slots=max(0, _int(e("DIGEST_NATIONAL_SLOTS"), 3)),
        digest_use_ai=_bool(e("DIGEST_USE_AI"), False),
        ai_provider=(e("AI_PROVIDER") or "mock").strip().lower(),
        ai_model=e("AI_MODEL") or "claude-opus-5-5",
        ai_effort=(e("AI_EFFORT") or "low").strip().lower(),
        allow_paid_api=_bool(e("ALLOW_PAID_API"), False),
        ai_daily_budget_usd=_float(e("AI_DAILY_BUDGET_USD"), 1.0),
        ai_monthly_budget_usd=_float(e("AI_MONTHLY_BUDGET_USD"), 10.0),
        ai_max_calls_per_day=_int(e("AI_MAX_CALLS_PER_DAY"), 50),
        ai_max_output_tokens=_int(e("AI_MAX_OUTPUT_TOKENS"), 2000),
        anthropic_api_key=e("ANTHROPIC_API_KEY") or "",
        telegram_enabled=_bool(e("TELEGRAM_ENABLED"), False),
        telegram_bot_token=e("TELEGRAM_BOT_TOKEN") or "",
        telegram_chat_id=e("TELEGRAM_CHAT_ID") or "",
        dashboard_password=e("DASHBOARD_PASSWORD") or "",
    )
    for key, value in overrides.items():
        setattr(s, key, value)
    return s
