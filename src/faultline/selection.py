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


def select_bundle(
    bundle: Bundle,
    *,
    services: list[str] | None = None,
    kinds: list[str] | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
) -> Bundle:
    validate_window(since, until)
    records = [
        e
        for e in bundle.evidence
        if (not services or e.service in services)
        and (not kinds or e.kind in kinds)
        and (since is None or e.timestamp >= since)
        and (until is None or e.timestamp <= until)
    ]
    if not records:
        raise ValueError("selection contains no evidence")
    return Bundle(title=bundle.title, question=bundle.question, evidence=records)
