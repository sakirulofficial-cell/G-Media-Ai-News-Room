"""Common types for AI content providers."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class StoryInput:
    """Everything a provider is allowed to use. Providers must not add facts
    that are not in ``title``/``summary``."""
    title: str
    summary: str
    category: str
    region: str
    language: str
    sources: list[dict] = field(default_factory=list)  # [{name, url, published_at}]


@dataclass
class GeneratedContent:
    headline: str
    poster_text: str
    summary: str
    caption_body: str
    hashtags: list[str]
    provider: str
    model: str = ""
    ai_generated: bool = False
    notes: list[str] = field(default_factory=list)   # uncertainty / editor notes
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0


class ProviderError(RuntimeError):
    """Raised when a provider cannot produce content (budget, API error...)."""
