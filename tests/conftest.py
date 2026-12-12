from pathlib import Path

import pytest

from faultline.evidence import load_bundle

EXAMPLE = Path(__file__).parents[1] / "examples/checkout-outage"


@pytest.fixture
def bundle():
    return load_bundle(EXAMPLE / "bundle.json")
