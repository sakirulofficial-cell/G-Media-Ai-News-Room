"""Small helpers that keep secrets out of the UI, logs and error messages."""
from __future__ import annotations

import hmac


def mask_secret(value: str | None, visible: int = 4) -> str:
    """Return a masked version of a secret, e.g. ``••••••abcd``."""
    if not value:
        return "(সেট করা নেই / not set)"
    if len(value) <= visible * 2:
        return "•" * len(value)
    return "•" * 8 + value[-visible:]


def scrub(text: str, *secrets: str | None) -> str:
    """Remove any secret values from a string (e.g. URLs inside exceptions)."""
    out = str(text)
    for secret in secrets:
        if secret:
            out = out.replace(secret, "***")
    return out


def check_password(given: str, expected: str) -> bool:
    """Constant-time password comparison."""
    if not expected:
        return True
    return hmac.compare_digest((given or "").encode("utf-8"), expected.encode("utf-8"))
