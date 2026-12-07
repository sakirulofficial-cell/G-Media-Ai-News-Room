"""Text helpers for Bengali + English news text."""
from __future__ import annotations

import html
import re
import unicodedata
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

BN_DIGITS = "০১২৩৪৫৬৭৮৯"
_TO_ASCII = str.maketrans(BN_DIGITS, "0123456789")
_TO_BN = str.maketrans("0123456789", BN_DIGITS)

BN_MONTHS = [
    "জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন",
    "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর",
]

_STOPWORDS = {
    # English
    "the", "a", "an", "of", "in", "on", "at", "to", "for", "and", "or", "is", "are",
    "was", "were", "be", "by", "with", "from", "as", "after", "over", "its", "it",
    "this", "that", "has", "have", "had", "will", "new", "says", "said", "amid",
    # Bengali
    "ও", "এবং", "এ", "এই", "সেই", "করে", "করা", "হয়", "হয়েছে", "হল", "হলো", "থেকে",
    "জন্য", "নিয়ে", "নিয়ে", "দিয়ে", "দিয়ে", "একটি", "এক", "আর", "না", "কি", "কী",
    "বলে", "তার", "তাঁর", "যে", "পর", "পরে", "মধ্যে", "উপর", "সঙ্গে", "সাথে", "বিষয়ে",
}

# Light-weight Bengali suffix stripping (very rough "stemmer").
_BN_SUFFIXES = sorted(
    ["গুলির", "গুলো", "গুলি", "দের", "েরা", "য়ের", "য়", "ের", "তে", "কে", "টি", "টা",
     "রা", "র", "ে"],
    key=len, reverse=True,
)

_PUNCT_RE = re.compile(r"[\s\W_]+", re.UNICODE)
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def to_ascii_digits(text: str) -> str:
    return (text or "").translate(_TO_ASCII)


def to_bn_digits(text: str | int) -> str:
    return str(text).translate(_TO_BN)


def strip_html(text: str) -> str:
    text = html.unescape(_TAG_RE.sub(" ", text or ""))
    return _WS_RE.sub(" ", text).strip()


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", to_ascii_digits(text or "")).lower()
    # Remove Bengali danda and other punctuation
    text = text.replace("।", " ").replace("॥", " ")
    return _WS_RE.sub(" ", _PUNCT_RE.sub(" ", text)).strip()


def _stem(token: str) -> str:
    if token.isascii():
        return token[:-1] if len(token) > 4 and token.endswith("s") else token
    for suf in _BN_SUFFIXES:
        if token.endswith(suf) and len(token) - len(suf) >= 2:
            return token[: -len(suf)]
    return token


def tokens(text: str) -> set[str]:
    return {
        _stem(t) for t in normalize(text).split()
        if t not in _STOPWORDS and len(t) > 1
    }


def char_ngrams(text: str, n: int = 3) -> set[str]:
    s = normalize(text).replace(" ", "")
    return {s[i:i + n] for i in range(max(0, len(s) - n + 1))}


def jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def dice(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return 2 * len(a & b) / (len(a) + len(b))


def similarity(a: str, b: str) -> float:
    """Similarity of two headlines in [0, 1] (same-language only)."""
    return max(dice(tokens(a), tokens(b)), jaccard(char_ngrams(a), char_ngrams(b)))


def is_bengali(text: str) -> bool:
    letters = [c for c in text or "" if c.isalpha()]
    if not letters:
        return False
    bn = sum(1 for c in letters if "ঀ" <= c <= "৿")
    return bn / len(letters) > 0.4


def contains_any(text: str, keywords) -> list[str]:
    """Return the keywords found in text (case-insensitive, substring match)."""
    low = (text or "").lower()
    return [k for k in keywords if k.lower() in low]


def truncate_words(text: str, max_chars: int) -> str:
    text = (text or "").strip()
    if len(text) <= max_chars:
        return text
    cut = text[:max_chars].rsplit(" ", 1)[0].rstrip(",;:-—–।")
    return cut + "…"


def first_sentences(text: str, max_chars: int = 300) -> str:
    text = strip_html(text)
    parts = re.split(r"(?<=[।.!?])\s+", text)
    out = ""
    for p in parts:
        if len(out) + len(p) + 1 > max_chars:
            break
        out = (out + " " + p).strip()
    return out or truncate_words(text, max_chars)


# ----------------------------------------------------------------- time ----
def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def bn_datetime(value: datetime | str | None, tz: str = "Asia/Kolkata", with_time: bool = True) -> str:
    """Format a timestamp in Bengali, e.g. '৭ ডিসেম্বর ২০২৬, সকাল ১০:৩০'."""
    dt = parse_iso(value) if isinstance(value, str) else value
    if dt is None:
        return "সময় অজানা"
    local = dt.astimezone(ZoneInfo(tz))
    date = f"{to_bn_digits(local.day)} {BN_MONTHS[local.month - 1]} {to_bn_digits(local.year)}"
    if not with_time:
        return date
    h = local.hour
    period = "রাত" if h < 4 else "ভোর" if h < 6 else "সকাল" if h < 12 else "দুপুর" if h < 16 else "বিকেল" if h < 18 else "সন্ধ্যা" if h < 20 else "রাত"
    h12 = h % 12 or 12
    return f"{date}, {period} {to_bn_digits(h12)}:{to_bn_digits(f'{local.minute:02d}')}"


def age_text_bn(value: datetime | str | None, now: datetime | None = None) -> str:
    dt = parse_iso(value) if isinstance(value, str) else value
    if dt is None:
        return "সময় অজানা"
    minutes = int(((now or utcnow()) - dt).total_seconds() // 60)
    if minutes < 1:
        return "এইমাত্র"
    if minutes < 60:
        return f"{to_bn_digits(minutes)} মিনিট আগে"
    if minutes < 60 * 24:
        return f"{to_bn_digits(minutes // 60)} ঘণ্টা আগে"
    return f"{to_bn_digits(minutes // 1440)} দিন আগে"
