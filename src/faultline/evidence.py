import hashlib
from pathlib import Path

from .models import Analysis, Bundle

MAX_BUNDLE_BYTES = 128_000


def load_bundle(path: Path) -> Bundle:
    # Bound reads before parsing, including files that grow after stat().
    with path.open("rb") as stream:
        raw = stream.read(MAX_BUNDLE_BYTES + 1)
    if len(raw) > MAX_BUNDLE_BYTES:
        raise ValueError("bundle exceeds 128 KB; narrow the incident window")
    return Bundle.model_validate_json(raw)


def fingerprint(bundle: Bundle) -> str:
    return hashlib.sha256(bundle.model_dump_json().encode()).hexdigest()


class EvidenceStore:
    def __init__(self, bundle: Bundle):
        self.bundle = bundle
        self.by_id = {e.id: e for e in bundle.evidence}
