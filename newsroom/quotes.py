"""Verbatim quotation finder ("উদ্ধৃতি").

Finds statements that the SOURCE ARTICLES put inside quotation marks and works out who said them.

Rules (anti-fabrication, see CLAUDE.md):
* A quote is only ever text copied character-for-character from a source article. Nothing is
  paraphrased, completed, translated or "improved".
* The speaker is taken from the source text itself: a speech pattern next to the quote
  ("…বলেন X", '"…," said X') or a listed leader named in the same sentence. Anything else is
  marked "বক্তা যাচাই করুন" (verify the speaker). The editor always confirms the speaker before use.
* Every quote carries its source name, link and time.
"""
from __future__ import annotations

import re
import unicodedata

from .dedup import strip_tracking
from .priorities import Priorities, find_spans, load_priorities

MIN_CHARS, MAX_CHARS = 8, 300
MAX_PER_STORY = 5

QUOTE_RES = [
    re.compile(r"“([^“”]{%d,%d})”" % (MIN_CHARS, MAX_CHARS)),
    re.compile(r"\"([^\"]{%d,%d})\"" % (MIN_CHARS, MAX_CHARS)),
    re.compile(r"‘([^‘’]{%d,%d})’" % (MIN_CHARS, MAX_CHARS)),
]

BN_VERBS = (r"(?:বলেন|বললেন|বলেছেন|বলেছিলেন|জানান|জানালেন|জানিয়েছেন|মন্তব্য করেন|মন্তব্য করলেন|"
            r"দাবি করেন|দাবি করলেন|অভিযোগ করেন|অভিযোগ করলেন|ঘোষণা করেন|ঘোষণা করলেন)")
EN_VERBS = r"(?:said|says|told [\w ]{1,30}?|added|stated|declared|alleged)"
EN_NAME = r"([A-Z][\w.'’-]*(?:\s+[A-Z][\w.'’-]*){0,4})"

# speaker AFTER the quote:  “…”, বলেন X।   "…," said X.   "…," X said.   “…” বলে মন্তব্য করেন X।
AFTER_RES = [
    re.compile(r"^\s*[,،]?\s*(?:—\s*)?(?:বলে\s+)?" + BN_VERBS + r"\s+([^।.,!?\n“”\"]{2,60})"),
    re.compile(r"^\s*,?\s*" + EN_VERBS + r"\s+" + EN_NAME),
    re.compile(r"^\s*,?\s*" + EN_NAME + r"\s+" + EN_VERBS + r"\b"),
]
# speaker BEFORE the quote:  X বলেন, “…”   X said: "…"
BEFORE_BN = re.compile(r"([^।.!?\n“”\"]{2,80}?)\s+" + BN_VERBS + r"\s*[,:—-]?\s*$")
BEFORE_EN = re.compile(EN_NAME + r"\s+" + EN_VERBS + r"\s*[,:]?\s*$")

SENTENCE_END = re.compile(r"[।.!?\n]")
NEARBY_CHARS = 160
UNKNOWN_SPEAKER_BN = "বক্তা যাচাই করুন"
PRONOUNS = {"তিনি", "উনি", "তাঁরা", "তারা", "ও", "সে", "he", "she", "they"}


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text or "")


# Words around a speaker that are not part of the speaker's name/role ("এদিন বিধানসভায় X বলেন").
CONTEXT_WORDS = {"আজ", "এদিন", "সেদিন", "তিনি", "উনি", "তাঁরা", "তারা", "পরে", "এরপর", "আরও", "এখানে", "সেখানে",
                 "রবিবার", "সোমবার", "মঙ্গলবার", "বুধবার", "বৃহস্পতিবার", "শুক্রবার", "শনিবার",
                 "he", "she", "they", "also", "later", "today", "on", "monday", "tuesday", "wednesday",
                 "thursday", "friday", "saturday", "sunday"}
CONTEXT_ENDINGS = ("সভায়", "সভাতে", "বৈঠকে", "সম্মেলনে", "মঞ্চে", "মিছিলে", "অধিবেশনে", "প্রচারে", "সফরে")


def _is_context(word: str) -> bool:
    w = word.strip(",:;").lower()
    return w in CONTEXT_WORDS or w.endswith(CONTEXT_ENDINGS)


def _clean_phrase(phrase: str, max_words: int = 8) -> str:
    """Trim words like 'এদিন', 'বিধানসভায়', 'তিনি' that are not the speaker. Never adds words."""
    words = _nfc(phrase).strip(" ,:;—-–'\"").split()
    ctx = [i for i, w in enumerate(words) if _is_context(w)]
    if ctx and ctx[-1] < len(words) - 1:
        words = words[ctx[-1] + 1:]  # "বিধানসভার বাজেট অধিবেশনে নমুনা মন্ত্রী ক" -> "নমুনা মন্ত্রী ক"
    while words and _is_context(words[0]):
        words.pop(0)
    while words and _is_context(words[-1]):
        words.pop()
    return " ".join(words[-max_words:]).strip(" ,:;—-–").rstrip(".")


def _people(pr: Priorities) -> list[tuple[str, str, str]]:
    """(alias, display name, level) for every listed person."""
    out = []
    for level, people in (("west_bengal", pr.west_bengal_people), ("national", pr.national_people)):
        for p in people:
            out += [(a, p["name"], level) for a in p["aliases"]]
    return out


def _is_subject(text: str, end: int, alias: str) -> bool:
    """A Bengali name followed directly by a case ending (অধিকারীর, মমতাকে) is not the speaker."""
    if alias.isascii() or end >= len(text):
        return True
    return not ("\u0980" <= text[end] <= "\u09ff")


def _known_in(phrase: str, people) -> tuple[str, str] | None:
    for alias, name, level in people:
        if any(_is_subject(phrase, e, alias) for _s, e in find_spans(phrase, alias)):
            return name, level
    return None


def _sentence_window(text: str, start: int, end: int) -> tuple[int, int]:
    """Bounds of the sentence(s) around a quote, limited to NEARBY_CHARS each side."""
    lo = max(0, start - NEARBY_CHARS)
    before = text[lo:start]
    cuts = [m.end() for m in SENTENCE_END.finditer(before)]
    lo = lo + cuts[-1] if cuts else lo
    hi = min(len(text), end + NEARBY_CHARS)
    m = SENTENCE_END.search(text, end + 1, hi) if end + 1 < hi else None
    return lo, (m.start() if m else hi)


def _attribute(text: str, start: int, end: int, people) -> dict:
    """Who said the quote at text[start:end] (the span includes the quote marks)."""
    lo, hi = _sentence_window(text, start, end)
    after, before = text[end:hi + 1], text[lo:start]
    phrase, after_match = "", False
    for rx in AFTER_RES:
        m = rx.search(after)
        if m:
            phrase, after_match = m.group(1), True
            break
    if not phrase:
        m = BEFORE_EN.search(before) or BEFORE_BN.search(before)
        if m:
            phrase = m.group(1)
    if phrase and phrase.split()[-1].strip(",:;").lower() in PRONOUNS and not after_match:
        # "…তিনি বলেন" / "he said": the speaker is named in an earlier sentence. Guessing from nearby
        # names could put words in the wrong person's mouth, so leave it to the editor.
        return {"speaker": "", "speaker_basis": "", "level": ""}
    if phrase:
        known = _known_in(phrase, people)
        if known:
            return {"speaker": known[0], "speaker_basis": "pattern", "level": known[1]}
        cleaned = _clean_phrase(phrase)
        if cleaned:
            return {"speaker": cleaned, "speaker_basis": "pattern", "level": ""}
    # No speech pattern: nearest listed leader in the same sentence, outside the quote itself.
    best = None
    for alias, name, level in people:
        for s, e in find_spans(text[lo:hi], alias):
            s, e = s + lo, e + lo
            if start <= s < end or not _is_subject(text, e, alias):
                continue  # a name inside the quote, or with a case ending, is not the speaker
            dist = start - e if e <= start else s - end
            if best is None or dist < best[0]:
                best = (dist, name, level)
    if best:
        return {"speaker": best[1], "speaker_basis": "nearby", "level": best[2]}
    return {"speaker": "", "speaker_basis": "", "level": ""}


def extract_from_text(text: str, pr: Priorities | None = None) -> list[dict]:
    text = _nfc(text)
    people = _people(pr or load_priorities())
    found, taken = [], []
    for rx in QUOTE_RES:
        for m in rx.finditer(text):
            if any(s <= m.start() < e for s, e in taken):
                continue
            quote = " ".join(m.group(1).split()).rstrip(" ,;:")
            if len(quote.split()) < 2:
                continue
            taken.append(m.span())
            found.append({"text": quote, "_pos": m.start(), **_attribute(text, m.start(), m.end(), people)})
    found.sort(key=lambda q: q.pop("_pos"))
    return found


def _rank(q: dict) -> tuple:
    level_rank = {"west_bengal": 0, "national": 1}.get(q["level"], 2)
    basis_rank = {"pattern": 0, "nearby": 1}.get(q["speaker_basis"], 2)
    return (level_rank, basis_rank)


def extract_quotes(articles: list[dict], pr: Priorities | None = None, limit: int = MAX_PER_STORY) -> list[dict]:
    """Verbatim quotes from a story's articles, listed leaders (West Bengal first) at the top."""
    pr = pr or load_priorities()
    out, seen = [], set()
    ordered = sorted(articles, key=lambda a: int(a.get("source_reliability", 3)))
    for a in ordered:
        for field_name in ("title", "summary"):
            for q in extract_from_text(a.get(field_name) or "", pr):
                key = re.sub(r"\W+", "", q["text"]).lower()
                if key in seen:
                    continue
                seen.add(key)
                q.update({"source_name": a["source_name"], "url": strip_tracking(a["url"]),
                          "published_at": a.get("published_at"), "language": a.get("language", "bn")})
                out.append(q)
    out.sort(key=_rank)  # stable: keeps source order inside each rank
    return out[:limit]


def speaker_label_bn(q: dict) -> str:
    if not q.get("speaker"):
        return UNKNOWN_SPEAKER_BN
    if q.get("speaker_basis") == "nearby":
        return f"{q['speaker']} (সম্ভাব্য — যাচাই করুন)"
    return q["speaker"]


def quote_in_source(quote: str, articles: list[dict]) -> bool:
    """True when the quote text appears word-for-word in one of the source articles."""
    def norm(t: str) -> str:
        return " ".join(re.sub(r"[“”‘’\"']", " ", _nfc(t)).split()).lower()
    needle = norm(quote)
    return bool(needle) and any(needle in norm(f"{a['title']} {a.get('summary', '')}") for a in articles)
