"""Deterministic evidence scoping before any model sees the bundle."""

from datetime import datetime

from .models import Bundle


def parse_boundary(value: str | None) -> datetime | None:
    if value is None:
        return None
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.utcoffset() is None:
        raise ValueError("time boundaries must include a timezone")
    return parsed
