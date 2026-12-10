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
