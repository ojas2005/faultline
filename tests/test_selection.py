from datetime import UTC, datetime

import pytest

from faultline.selection import parse_boundary, select_bundle, validate_window


def test_parse_boundary_offsets():
    assert parse_boundary(None) is None
    assert parse_boundary("2026-11-17T10:00:00Z").utcoffset().total_seconds() == 0
    assert parse_boundary("2026-11-17T15:30:00+05:30") == parse_boundary("2026-11-17T10:00:00Z")
    with pytest.raises(ValueError, match="timezone"):
        parse_boundary("2026-11-17T10:00:00")


def test_window_reversed():
    with pytest.raises(ValueError, match="after"):
        validate_window(
            parse_boundary("2026-11-18T00:00:00Z"), parse_boundary("2026-11-17T00:00:00Z")
        )
    with pytest.raises(ValueError, match="timezone"):
        validate_window(datetime(2026, 11, 17), None)


def test_selection_service_kind(bundle):
    selected = select_bundle(bundle, services=["checkout"], kinds=["deployment"])
    assert {e.id for e in selected.evidence} == {"E002", "E010"}
    assert len(bundle.evidence) == 12


def test_selection_time_inclusive(bundle):
    instant = datetime(2026, 11, 17, 10, 2, 37, tzinfo=UTC)
    selected = select_bundle(bundle, since=instant, until=instant)
    assert [e.id for e in selected.evidence] == ["E002"]


def test_empty_selection(bundle):
    with pytest.raises(ValueError, match="no evidence"):
        select_bundle(bundle, services=["nonexistent"])
