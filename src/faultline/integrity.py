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
