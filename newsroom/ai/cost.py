"""Cost controls for paid AI providers.

* Price table (USD per 1M tokens) used to compute the cost of each call.
* Daily + monthly budget and daily call limit checked BEFORE every call,
  using a worst-case estimate (full max_tokens output).
"""
from __future__ import annotations

from dataclasses import dataclass

from ..textutils import utcnow

# USD per 1M tokens (input, output). Update if your provider changes prices.
PRICES_PER_MTOK = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
}
DEFAULT_PRICE = (5.00, 25.00)  # conservative fallback for unknown models


def price_for(model: str) -> tuple[float, float]:
    return PRICES_PER_MTOK.get(model, DEFAULT_PRICE)


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    pin, pout = price_for(model)
    return round(input_tokens / 1e6 * pin + output_tokens / 1e6 * pout, 6)


def estimate_tokens(text: str) -> int:
    # Bengali script uses more tokens per character than English; be pessimistic.
    return max(1, int(len(text) * 1.2))


@dataclass
class BudgetStatus:
    allowed: bool
    reason_bn: str
    spent_today: float
    spent_month: float
    calls_today: int


def check_budget(db, settings, estimated_cost: float = 0.0) -> BudgetStatus:
    now = utcnow()
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0).isoformat()
    spent_today, calls_today = db.ai_spend_since(day_start)
    spent_month, _ = db.ai_spend_since(month_start)
    if calls_today >= settings.ai_max_calls_per_day:
        return BudgetStatus(False, f"আজকের AI কল সীমা ({settings.ai_max_calls_per_day}) শেষ।",
                            spent_today, spent_month, calls_today)
    if spent_today + estimated_cost > settings.ai_daily_budget_usd:
        return BudgetStatus(False, f"দৈনিক AI বাজেট (${settings.ai_daily_budget_usd:.2f}) পেরিয়ে যাবে।",
                            spent_today, spent_month, calls_today)
    if spent_month + estimated_cost > settings.ai_monthly_budget_usd:
        return BudgetStatus(False, f"মাসিক AI বাজেট (${settings.ai_monthly_budget_usd:.2f}) পেরিয়ে যাবে।",
                            spent_today, spent_month, calls_today)
    return BudgetStatus(True, "বাজেটের মধ্যে আছে।", spent_today, spent_month, calls_today)
