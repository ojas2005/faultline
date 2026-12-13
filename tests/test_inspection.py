import json

from faultline.inspection import coverage_warnings, inspect_bundle, sensitive_records


def test_inspection_summary(bundle):
    summary = inspect_bundle(bundle)
    assert summary["records"] == 12
    assert summary["services"]["checkout"] == 5
    assert summary["duration_seconds"] == 1289
    assert summary["warnings"] == []
    assert summary["sensitive_records"] == []


def test_sensitive_metadata_never_leaks(bundle):
    changed = bundle.model_copy(deep=True)
    key = "sk-ant-" + "a" * 32
    changed.question += " " + key
    changed.evidence[0].source = "Bearer " + "b" * 30
    hits = sensitive_records(changed)
    assert {hit["record_id"] for hit in hits} == {"bundle", "E001"}
    assert key not in json.dumps(hits)
    assert "b" * 30 not in json.dumps(hits)


def test_missing_coverage(bundle):
    changed = bundle.model_copy(deep=True)
    changed.evidence = [changed.evidence[0]]
    warnings = coverage_warnings(changed)
    assert any("deployment" in warning for warning in warnings)
    assert any("one observation time" in warning for warning in warnings)
