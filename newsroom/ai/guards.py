"""Safety checks applied to EVERY generated text, whatever the provider.

They catch the two most common ways AI text drifts from the source:
* quotations that do not appear in the source text  -> possible fabricated quote
* numbers that do not appear in the source text     -> possible invented figure
"""
from __future__ import annotations

import re

from ..textutils import to_ascii_digits

_QUOTE_RE = re.compile(r"[\"“‘']([^\"”’']{6,})[\"”’']")
_NUM_RE = re.compile(r"\d+(?:[.,]\d+)?")


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", to_ascii_digits(text or "")).strip().lower()


def check_against_source(generated_texts: list[str], source_text: str) -> list[str]:
    src = _norm(source_text)
    src_numbers = set(_NUM_RE.findall(src))
    warnings: list[str] = []
    seen = set()
    for text in generated_texts:
        t = to_ascii_digits(text or "")
        for quote in _QUOTE_RE.findall(t):
            q = _norm(quote)
            if q not in src and q not in seen:
                seen.add(q)
                warnings.append(f"⚠️ সম্ভাব্য বানানো উদ্ধৃতি: “{quote[:80]}” — মূল সূত্রে পাওয়া যায়নি। মুছে ফেলুন বা যাচাই করুন।")
        for num in _NUM_RE.findall(t):
            if num not in src_numbers and num not in seen:
                seen.add(num)
                warnings.append(f"⚠️ সংখ্যা '{num}' মূল সূত্রে পাওয়া যায়নি — যাচাই করুন।")
    return warnings
