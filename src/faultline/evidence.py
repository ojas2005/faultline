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

    def search(self, query: str) -> list[dict]:
        terms = query.casefold().split()
        if not terms:
            raise ValueError("search query cannot be blank")
        ranked = sorted(
            self.bundle.evidence,
            key=lambda e: sum(t in f"{e.service} {e.kind} {e.text}".casefold() for t in terms),
            reverse=True,
        )
        return [
            e.model_dump(mode="json")
            for e in ranked
            if any(t in f"{e.service} {e.kind} {e.text}".casefold() for t in terms)
        ][:12]

    def read(self, evidence_id: str) -> dict:
        if evidence_id not in self.by_id:
            raise ValueError(f"unknown evidence ID: {evidence_id}")
        return self.by_id[evidence_id].model_dump(mode="json")

    def validate(self, analysis: Analysis) -> None:
        for finding in analysis.findings:
            for citation in finding.supporting + finding.contradicting:
                evidence = self.by_id.get(citation.evidence_id)
                if evidence is None or citation.quote not in evidence.text:
                    raise ValueError(f"unverifiable citation: {citation.evidence_id}")
