"""AI provider selection.

Default is the free offline TemplateProvider. A paid provider is returned only
when Settings.paid_ai_allowed is True (live mode + explicit opt-in + key).
To add another provider (e.g. OpenAI or Gemini) implement a class with
``name``, ``is_paid`` and ``generate(story) -> GeneratedContent`` and register
it in ``get_provider``.
"""
from __future__ import annotations

from .base import GeneratedContent, ProviderError, StoryInput
from .mock import TemplateProvider

__all__ = ["GeneratedContent", "ProviderError", "StoryInput", "get_provider", "provider_status_bn"]


def get_provider(settings, db):
    if settings.paid_ai_allowed and settings.ai_provider == "anthropic":
        from .anthropic_provider import AnthropicProvider
        return AnthropicProvider(settings, db)
    return TemplateProvider()


def provider_status_bn(settings) -> str:
    if settings.paid_ai_allowed:
        return f"✅ পেইড AI চালু: {settings.ai_provider} / {settings.ai_model}"
    reasons = []
    if settings.is_test_mode:
        reasons.append("টেস্ট মোড")
    if not settings.allow_paid_api:
        reasons.append("ALLOW_PAID_API=false")
    if settings.ai_provider == "mock":
        reasons.append("AI_PROVIDER=mock")
    if not settings.anthropic_api_key:
        reasons.append("API key নেই")
    return "🧪 বিনামূল্যের টেমপ্লেট মোড (পেইড AI বন্ধ: " + ", ".join(reasons) + ")"
