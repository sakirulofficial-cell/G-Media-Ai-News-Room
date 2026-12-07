"""Editorial priority score (0-100).

Transparent, rule-based score with a breakdown the editor can read. It is an
editorial *priority indicator* — it does NOT predict or guarantee virality,
reach or monetization.
"""
from __future__ import annotations

from datetime import datetime

from .priorities import MAX_PRIORITY_POINTS, Priorities, analyze
from .textutils import contains_any, parse_iso, utcnow

SCORE_DISCLAIMER_BN = ("স্কোরটি শুধু সম্পাদকীয় অগ্রাধিকার বোঝায়; এটি ভাইরাল হওয়া, রিচ বা "
                       "মনিটাইজেশনের কোনো নিশ্চয়তা নয়।")

COMPONENT_LABELS_BN = {
    "recency": "সাম্প্রতিকতা",
    "region": "আঞ্চলিক প্রাসঙ্গিকতা",
    "confirmation": "একাধিক সূত্রে নিশ্চিতকরণ",
    "reliability": "সূত্রের নির্ভরযোগ্যতা",
    "category": "বিষয়ের গুরুত্ব",
    "public_interest": "জনস্বার্থ / প্রভাব",
    "trending": "আগ্রহ / ট্রেন্ডিং সংকেত",
    "priority": "অগ্রাধিকারের বিষয় (পশ্চিমবঙ্গ ও জাতীয় রাজনীতি)",
    "risk_penalty": "ঝুঁকি কর্তন",
}
MAX_POINTS = {"recency": 20, "region": 20, "confirmation": 15, "reliability": 10,
              "category": 10, "public_interest": 10, "trending": 15, "priority": MAX_PRIORITY_POINTS}

CATEGORY_WEIGHT = {"politics": 10, "weather": 9, "health": 8, "education": 8, "crime": 7,
                   "business": 7, "sports": 7, "entertainment": 6, "science": 5, "technology": 5,
                   "general": 4}
REGION_POINTS = {"west_bengal": 20, "india": 13, "international": 7}

PUBLIC_INTEREST_WORDS = [
    "alert", "warning", "advisory", "deadline", "result", "exam", "fare", "price hike", "holiday",
    "scheme", "salary", "da ", "metro", "train", "power cut", "water supply", "helpline",
    "সতর্কতা", "সতর্কবার্তা", "নির্দেশিকা", "শেষ তারিখ", "ফল প্রকাশ", "পরীক্ষা", "ভাড়া", "দাম বাড়",
    "ছুটি", "প্রকল্প", "বেতন", "ডিএ", "মেট্রো", "ট্রেন", "লোডশেডিং", "জল সরবরাহ", "হেল্পলাইন",
    "লক্ষ্মীর ভাণ্ডার", "নিয়োগ", "চাকরি",
]
TRENDING_WORDS = [
    "breaking", "record", "first time", "historic", "wins", "won", "final", "viral", "ipl",
    "world cup", "durga puja", "box office", "launch", "cyclone",
    "ব্রেকিং", "রেকর্ড", "প্রথমবার", "ঐতিহাসিক", "জয়", "জিতল", "ফাইনাল", "দুর্গাপুজো", "পুজো",
    "মোহনবাগান", "ইস্টবেঙ্গল", "বিশ্বকাপ", "ঘূর্ণিঝড়", "উদ্বোধন", "মুক্তি",
]
RISK_PENALTY = {"confirmed": 0, "single_source": -3, "unverified": -8, "high_risk": -15}


def priority_label_bn(score: int) -> str:
    if score >= 80:
        return "🔥 শীর্ষ অগ্রাধিকার"
    if score >= 60:
        return "⭐ গুরুত্বপূর্ণ"
    if score >= 40:
        return "• সাধারণ"
    return "▫️ কম অগ্রাধিকার"


def _recency_points(published: datetime | None, now: datetime) -> int:
    if published is None:
        return 5
    hours = max(0.0, (now - published).total_seconds() / 3600)
    if hours <= 1:
        return 20
    if hours <= 3:
        return 16
    if hours <= 6:
        return 12
    if hours <= 12:
        return 8
    if hours <= 24:
        return 4
    return 0


def score_story(story: dict, articles: list[dict], verification_status: str,
                now: datetime | None = None, priorities: Priorities | None = None) -> tuple[int, dict]:
    now = now or utcnow()
    text = " ".join(f"{a['title']} {a.get('summary', '')}" for a in articles)
    times = [t for t in (parse_iso(a.get("published_at")) for a in articles) if t]
    sources = {a["source_name"] for a in articles}
    best_rel = min(int(a.get("source_reliability", 3)) for a in articles)

    parts = {
        "recency": _recency_points(max(times) if times else None, now),
        "region": REGION_POINTS.get(story.get("region"), 7),
        "confirmation": {1: 0, 2: 8, 3: 12}.get(len(sources), 15),
        "reliability": {1: 10, 2: 7, 3: 2}.get(best_rel, 2),
        "category": CATEGORY_WEIGHT.get(story.get("category"), 4),
        "public_interest": min(10, 4 * len(contains_any(text, PUBLIC_INTEREST_WORDS))),
        "trending": min(15, 5 * len(contains_any(text, TRENDING_WORDS))),
        "priority": analyze(text, story.get("region"), priorities).points,
        "risk_penalty": RISK_PENALTY.get(verification_status, 0),
    }
    total = max(0, min(100, sum(parts.values())))
    breakdown = {k: {"points": v, "max": MAX_POINTS.get(k, 0), "label_bn": COMPONENT_LABELS_BN[k]}
                 for k, v in parts.items()}
    return total, breakdown
