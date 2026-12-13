import json
from pathlib import Path

import pytest
from test_evidence import EXAMPLE

from faultline.demo import DemoBackend
from faultline.integrity import artifact_digest, build_manifest, read_artifact, verify_artifacts
from faultline.pipeline import investigate
from faultline.report import artifact_payloads, inline, write_artifacts


async def test_verify_valid(bundle, tmp_path):
    run = await investigate(bundle, DemoBackend(EXAMPLE / "demo-responses.json"), mode="demo")
    path = write_artifacts(tmp_path / "dossier", run, bundle)
    verified = verify_artifacts(path)
    assert verified == {
        "valid": True,
        "mode": "demo",
        "bundle_sha256": run.bundle_sha256,
        "files_verified": 3,
    }


@pytest.mark.parametrize("name", ["report.md", "investigation.json", "evidence.json"])
async def test_corrupted_artifact(bundle, tmp_path, name):
    run = await investigate(bundle, DemoBackend(EXAMPLE / "demo-responses.json"), mode="demo")
    path = write_artifacts(tmp_path / "dossier", run, bundle)
    with (path / name).open("ab") as stream:
        stream.write(b"edited")
    with pytest.raises(ValueError, match="hash mismatch"):
        verify_artifacts(path)
