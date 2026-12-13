from pathlib import Path

import pytest
from pydantic import ValidationError

from faultline.demo import DemoBackend
from faultline.evidence import EvidenceStore, fingerprint, load_bundle
from faultline.models import Bundle

EXAMPLE = Path(__file__).parents[1] / "examples/checkout-outage"


@pytest.fixture
def bundle():
    return load_bundle(EXAMPLE / "bundle.json")


def test_duplicate_and_naive_time_rejected(bundle):
    data = bundle.model_dump(mode="json")
    data["evidence"].append(data["evidence"][0])
    with pytest.raises(ValidationError, match="duplicate"):
        Bundle.model_validate(data)
    data["evidence"].pop()
    data["evidence"][0]["timestamp"] = "2026-11-17T09:58:12"
    with pytest.raises(ValidationError, match="timezone"):
        Bundle.model_validate(data)


def test_bounded_input(tmp_path):
    path = tmp_path / "large.json"
    path.write_bytes(b" " * 128001)
    with pytest.raises(ValueError, match="128 KB"):
        load_bundle(path)


def test_search_and_hash(bundle):
    store = EvidenceStore(bundle)
    assert store.search("DB_POOL_MAX")[0]["id"] == "E002"
    assert store.search("unknown-term") == []
    with pytest.raises(ValueError):
        store.read("../../.env")
    with pytest.raises(ValueError):
        store.search("   ")
    assert fingerprint(bundle) == fingerprint(bundle.model_copy(deep=True))
    changed = bundle.model_copy(deep=True)
    changed.evidence[0].text += " changed"
    assert fingerprint(bundle) != fingerprint(changed)


async def test_quotes_cannot_be_fabricated(bundle):
    store = EvidenceStore(bundle)
    result = await DemoBackend(EXAMPLE / "demo-responses.json").run("changes", store, "")
    store.validate(result.analysis)
    result.analysis.findings[0].supporting[0].quote = "fabricated quotation"
    with pytest.raises(ValueError, match="unverifiable"):
        store.validate(result.analysis)
