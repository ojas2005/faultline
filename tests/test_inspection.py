import json

from faultline.inspection import coverage_warnings, inspect_bundle, sensitive_records


def test_inspection_summary(bundle):
    summary = inspect_bundle(bundle)
    assert summary["records"] == 12
    assert summary["services"]["checkout"] == 5
    assert summary["duration_seconds"] == 1289
    assert summary["warnings"] == []
    assert summary["sensitive_records"] == []
