"""Editorial priorities: West Bengal politics first, then national politics.

The list of leaders and political keywords lives in ``config/priorities.yaml`` (or, once an editor saves
it from the dashboard, ``data/priorities.yaml``). Matching is plain and transparent: a story mentions a
listed name or keyword, or it does not. Nothing here creates facts about anyone; it only decides
*which* stories editors see first.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .config import CONFIG_DIR

DEFAULT_FILE = CONFIG_DIR / "priorities.yaml"
DEFAULT_POINTS = {"west_bengal_person": 20, "west_bengal_politics": 14, "national_person": 10,
                  "national_politics": 8}
MAX_PRIORITY_POINTS = 20
LIST_KEYS = ("west_bengal_politics_keywords", "west_bengal_only_keywords", "national_politics_keywords")
PEOPLE_KEYS = ("west_bengal_people", "national_people")

LEVEL_LABELS_BN = {
    "west_bengal_person": "🏛️ পশ্চিমবঙ্গের নেতা-মন্ত্রী",
    "west_bengal_politics": "🏛️ পশ্চিমবঙ্গের রাজনীতি",
    "national_person": "🇮🇳 জাতীয় নেতা",
    "national_politics": "🇮🇳 জাতীয় রাজনীতি",
}

_cache: dict[str, tuple[float, dict]] = {}


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text or "")


@dataclass
class Priorities:
    points: dict = field(default_factory=lambda: dict(DEFAULT_POINTS))
    west_bengal_people: list[dict] = field(default_factory=list)
    national_people: list[dict] = field(default_factory=list)
    west_bengal_politics_keywords: list[str] = field(default_factory=list)
    west_bengal_only_keywords: list[str] = field(default_factory=list)
    national_politics_keywords: list[str] = field(default_factory=list)
    source_file: str = ""

    @classmethod
    def from_dict(cls, data: dict, source_file: str = "") -> "Priorities":
        data = data or {}
        points = dict(DEFAULT_POINTS)
        for k, v in (data.get("points") or {}).items():
            if k in points:
                points[k] = max(0, min(MAX_PRIORITY_POINTS, int(v)))
        kwargs = {"points": points, "source_file": source_file}
        for key in PEOPLE_KEYS:
            people = []
            for p in data.get(key) or []:
                if isinstance(p, str):
                    p = {"name": p, "aliases": [p]}
                name = _nfc(str(p.get("name", ""))).strip()
                aliases = [_nfc(str(a)).strip() for a in (p.get("aliases") or [name]) if str(a).strip()]
                if name and aliases:
                    people.append({"name": name, "aliases": aliases})
            kwargs[key] = people
        for key in LIST_KEYS:
            kwargs[key] = [_nfc(str(k)).strip() for k in data.get(key) or [] if str(k).strip()]
        return cls(**kwargs)

    def to_dict(self) -> dict:
        return {"points": self.points, **{k: getattr(self, k) for k in PEOPLE_KEYS + LIST_KEYS}}


def priorities_path(settings=None) -> Path:
    """Editor-saved list (data/priorities.yaml) wins over the bundled default."""
    if settings is not None:
        override = Path(settings.data_dir) / "priorities.yaml"
        if override.exists():
            return override
    return DEFAULT_FILE


def load_priorities(settings=None, path: Path | None = None) -> Priorities:
    path = Path(path) if path else priorities_path(settings)
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return Priorities()
    cached = _cache.get(str(path))
    if cached and cached[0] == mtime:
        return cached[1]
    with open(path, encoding="utf-8") as fh:
        pr = Priorities.from_dict(yaml.safe_load(fh) or {}, str(path))
    _cache[str(path)] = (mtime, pr)
    return pr


def save_priorities(settings, pr: Priorities) -> Path:
    path = Path(settings.data_dir) / "priorities.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    header = ("# Saved from the G Media dashboard (সিস্টেম → নেতা-মন্ত্রীর তালিকা).\n"
              "# Delete this file to go back to config/priorities.yaml.\n")
    path.write_text(header + yaml.safe_dump(pr.to_dict(), allow_unicode=True, sort_keys=False), encoding="utf-8")
    _cache.pop(str(path), None)
    return path


# ---------------------------------------------------------------- matching --
def _pattern(alias: str) -> re.Pattern:
    """English aliases match whole words (so 'Modi' never matches 'modified'); Bengali ones match
    as substrings so case endings (মমতা বন্দ্যোপাধ্যায়ের, বিধানসভায়) still count."""
    esc = re.escape(alias)
    if alias.isascii():
        return re.compile(rf"(?<![\w]){esc}(?:s|'s|’s)?(?![\w])", re.IGNORECASE)
    return re.compile(esc)


_pattern_cache: dict[str, re.Pattern] = {}


def find_spans(text: str, alias: str) -> list[tuple[int, int]]:
    pat = _pattern_cache.get(alias)
    if pat is None:
        pat = _pattern_cache[alias] = _pattern(alias)
    return [m.span() for m in pat.finditer(text)]


def matches(text: str, keywords: list[str]) -> list[str]:
    text = _nfc(text)
    return [k for k in keywords if find_spans(text, k)]


def find_people(text: str, people: list[dict]) -> list[str]:
    """Display names of listed people mentioned in the text (in list order)."""
    text = _nfc(text)
    return [p["name"] for p in people if any(find_spans(text, a) for a in p["aliases"])]


@dataclass
class PriorityResult:
    points: int = 0
    level: str = ""                       # one of LEVEL_LABELS_BN keys, or ""
    west_bengal_people: list[str] = field(default_factory=list)
    national_people: list[str] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    region: str | None = None             # refined region, if the match decides it

    @property
    def people(self) -> list[str]:
        return self.west_bengal_people + self.national_people

    @property
    def label_bn(self) -> str:
        return LEVEL_LABELS_BN.get(self.level, "")


def analyze(text: str, region: str, pr: Priorities | None = None) -> PriorityResult:
    """How much editorial priority a story gets from the WB-first politics list (max, not sum)."""
    pr = pr or load_priorities()
    text = _nfc(text)
    res = PriorityResult()
    res.west_bengal_people = find_people(text, pr.west_bengal_people)
    res.national_people = find_people(text, pr.national_people)
    wb_only = matches(text, pr.west_bengal_only_keywords)
    is_wb = region == "west_bengal" or bool(res.west_bengal_people) or bool(wb_only)
    wb_words = matches(text, pr.west_bengal_politics_keywords) if is_wb else []
    nat_words = matches(text, pr.national_politics_keywords)

    if res.west_bengal_people:
        res.level, res.region = "west_bengal_person", "west_bengal"
    elif is_wb and (wb_words or wb_only):
        res.level, res.region = "west_bengal_politics", "west_bengal"
    elif res.national_people:
        res.level = "national_person"
    elif nat_words:
        res.level = "national_politics"
    if res.level.startswith("national") and region == "international":
        res.region = "india"  # e.g. a foreign outlet reporting an Indian leader
    res.points = pr.points.get(res.level, 0) if res.level else 0
    res.keywords = (wb_only + wb_words if is_wb else []) + nat_words
    return res


def refine(text: str, category: str, region: str, pr: Priorities | None = None) -> tuple[str, str]:
    """Adjust (category, region) when a listed leader or political keyword decides it."""
    res = analyze(text, region, pr)
    if res.region:
        region = res.region
    if res.level and category == "general":
        category = "politics"
    return category, region
