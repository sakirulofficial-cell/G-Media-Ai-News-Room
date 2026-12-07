"""Duplicate detection.

Two levels:
1. Exact duplicates  -> same canonical URL (hash) -> skipped entirely.
2. Near duplicates   -> similar headline from another (or same) source within
   the time window -> grouped into the same *story* (cluster). Multiple
   independent sources in one story = cross-checking signal.

Limitation (documented): cross-language matching (Bengali vs English headline
of the same event) needs an AI provider; keyword matching cannot do it.
"""
from __future__ import annotations

import hashlib
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from .textutils import similarity

_TRACKING_PARAMS = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
                    "fbclid", "gclid", "ref", "ref_src", "cmpid", "ito", "from"}


def canonical_url(url: str) -> str:
    parts = urlsplit((url or "").strip())
    query = urlencode(sorted((k, v) for k, v in parse_qsl(parts.query) if k.lower() not in _TRACKING_PARAMS))
    path = parts.path.rstrip("/") or "/"
    return urlunsplit((parts.scheme.lower() or "https", parts.netloc.lower().removeprefix("www."), path, query, ""))


def strip_tracking(url: str) -> str:
    """Remove tracking parameters (utm_*, fbclid...) but keep the link otherwise unchanged."""
    parts = urlsplit((url or "").strip())
    query = urlencode([(k, v) for k, v in parse_qsl(parts.query) if k.lower() not in _TRACKING_PARAMS])
    return urlunsplit((parts.scheme, parts.netloc, parts.path, query, parts.fragment))


def url_hash(url: str) -> str:
    return hashlib.sha256(canonical_url(url).encode("utf-8")).hexdigest()


def find_matching_story(title: str, language: str, candidates: list[dict], threshold: float) -> tuple[int | None, float]:
    """Find the story whose articles have the most similar title.

    ``candidates`` are article dicts with ``story_id``, ``title``, ``language``.
    Returns (story_id, similarity) or (None, best_similarity).
    """
    best_id, best_sim = None, 0.0
    for art in candidates:
        if art.get("language") != language or art.get("story_id") is None:
            continue
        sim = similarity(title, art["title"])
        if sim > best_sim:
            best_id, best_sim = art["story_id"], sim
    if best_sim >= threshold:
        return best_id, best_sim
    return None, best_sim
