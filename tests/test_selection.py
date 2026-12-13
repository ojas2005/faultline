from datetime import UTC, datetime

import pytest

from faultline.selection import parse_boundary, select_bundle, validate_window


def test_parse_boundary_offsets():
    assert parse_boundary(None) is None
    assert parse_boundary("2026-11-17T10:00:00Z").utcoffset().total_seconds() == 0
    assert parse_boundary("2026-11-17T15:30:00+05:30") == parse_boundary("2026-11-17T10:00:00Z")
    with pytest.raises(ValueError, match="timezone"):
        parse_boundary("2026-11-17T10:00:00")
