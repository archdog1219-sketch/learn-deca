"""When the student's AI plan runs out, a free helper model keeps the tutor going.

The first "usage limit" answer starts a cooldown. While it lasts, every request goes straight to the helper instead of
trying the plan again, and after it the main model is tried once more. Nothing here is used unless a helper is set up.
"""

from __future__ import annotations

import time

COOLDOWN_SECONDS = 20 * 60
_limit_until = 0.0

_MARKERS = ("usage limit", "rate limit", "hit your limit", "reached its limit", "reached your limit", "quota", "too many requests", "credit balance", "out of credits", "limit reached")


def looks_like_usage_limit(text: str) -> bool:
    low = (text or "").lower()
    return any(m in low for m in _MARKERS)


def mark_limit(now: float | None = None) -> None:
    global _limit_until
    _limit_until = (now if now is not None else time.monotonic()) + COOLDOWN_SECONDS


def limit_active(now: float | None = None) -> bool:
    return (now if now is not None else time.monotonic()) < _limit_until


def clear() -> None:
    global _limit_until
    _limit_until = 0.0


def seconds_left(now: float | None = None) -> int:
    return max(0, int(_limit_until - (now if now is not None else time.monotonic())))
