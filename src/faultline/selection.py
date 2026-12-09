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


def validate_window(since: datetime | None, until: datetime | None) -> None:
    for value in (since, until):
        if value is not None and value.utcoffset() is None:
            raise ValueError("time boundaries must include a timezone")
    if since is not None and until is not None and since > until:
        raise ValueError("since must not be after until")
