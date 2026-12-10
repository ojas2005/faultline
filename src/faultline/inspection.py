"""Local diagnostics. Never prints detected credential values."""

import re
from collections import Counter

from .evidence import fingerprint
from .models import Bundle

PATTERNS = {
    "anthropic_key": re.compile(r"sk-ant-[A-Za-z0-9_-]{16,}"),
    "github_token": re.compile(r"(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"),
    "private_key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "bearer_token": re.compile(r"(?i)bearer\s+[A-Za-z0-9._~-]{20,}"),
}


def sensitive_records(bundle: Bundle) -> list[dict]:
    hits = []
    # Metadata also reaches the provider or saved artifacts, so inspect it too.
    fields = [("bundle", bundle.title + " " + bundle.question)]
    fields += [(e.id, f"{e.text} {e.source} {e.service}") for e in bundle.evidence]
    for record_id, text in fields:
        for category, pattern in PATTERNS.items():
            if pattern.search(text):
                hits.append({"record_id": record_id, "category": category})
    return hits


def coverage_warnings(bundle: Bundle) -> list[str]:
    kinds = {e.kind for e in bundle.evidence}
    warnings = []
    for kind in ("metric", "log", "deployment", "topology"):
        if kind not in kinds:
            warnings.append(f"No {kind} evidence; related mechanisms may be untestable.")
    if len({e.timestamp for e in bundle.evidence}) == 1:
        warnings.append("Only one observation time; onset and recovery cannot be compared.")
    return warnings


def inspect_bundle(bundle: Bundle) -> dict:
    times = sorted(e.timestamp for e in bundle.evidence)
    return {
        "title": bundle.title,
        "bundle_sha256": fingerprint(bundle),
        "records": len(bundle.evidence),
        "services": dict(sorted(Counter(e.service for e in bundle.evidence).items())),
        "kinds": dict(sorted(Counter(e.kind for e in bundle.evidence).items())),
        "start": times[0].isoformat(),
        "end": times[-1].isoformat(),
        "duration_seconds": (times[-1] - times[0]).total_seconds(),
        "warnings": coverage_warnings(bundle),
        "sensitive_records": sensitive_records(bundle),
    }
