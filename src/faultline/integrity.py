"""Integrity checks detect accidental edits, not an attacker replacing all hashes."""

import hashlib
import json
from pathlib import Path

from .evidence import EvidenceStore, fingerprint, load_bundle
from .models import Investigation

ARTIFACTS = ("report.md", "investigation.json", "evidence.json")
MAX_ARTIFACT_BYTES = 2_000_000


def artifact_digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_artifact(directory: Path, name: str) -> bytes:
    if name not in (*ARTIFACTS, "manifest.json"):
        raise ValueError("unexpected artifact name")
    path = directory / name
    if path.is_symlink():
        raise ValueError(f"artifact must not be a symlink: {name}")
    with path.open("rb") as stream:
        data = stream.read(MAX_ARTIFACT_BYTES + 1)
    if len(data) > MAX_ARTIFACT_BYTES:
        raise ValueError(f"artifact exceeds size limit: {name}")
    return data


def build_manifest(payloads: dict[str, bytes], run: Investigation) -> dict:
    if set(payloads) != set(ARTIFACTS):
        raise ValueError("artifact payload set is incomplete")
    return {
        "version": 1,
        "bundle_sha256": run.bundle_sha256,
        "mode": run.mode,
        "files": {name: artifact_digest(data) for name, data in payloads.items()},
        "notice": "Hashes detect accidental edits; causal claims require human review.",
    }


def verify_artifacts(directory: Path) -> dict:
    manifest = json.loads(read_artifact(directory, "manifest.json"))
    if manifest.get("version") != 1 or set(manifest.get("files", {})) != set(ARTIFACTS):
        raise ValueError("unsupported or incomplete manifest")
    for name in ARTIFACTS:
        if artifact_digest(read_artifact(directory, name)) != manifest["files"][name]:
            raise ValueError(f"artifact hash mismatch: {name}")
    bundle = load_bundle(directory / "evidence.json")
    run = Investigation.model_validate_json(read_artifact(directory, "investigation.json"))
    if fingerprint(bundle) != run.bundle_sha256 or run.bundle_sha256 != manifest["bundle_sha256"]:
        raise ValueError("evidence fingerprint mismatch")
    if run.mode != manifest["mode"] or run.title != bundle.title:
        raise ValueError("artifact metadata mismatch")
    if [r.role for r in run.results] != ["telemetry", "changes", "dependencies", "skeptic"]:
        raise ValueError("incomplete or reordered agent results")
    store = EvidenceStore(bundle)
    for result in run.results:
        store.validate(result.analysis)
    return {
        "valid": True,
        "mode": run.mode,
        "bundle_sha256": run.bundle_sha256,
        "files_verified": len(ARTIFACTS),
    }
