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


async def test_rehashed_wrong_citation(bundle, tmp_path):
    run = await investigate(bundle, DemoBackend(EXAMPLE / "demo-responses.json"), mode="demo")
    path = write_artifacts(tmp_path / "dossier", run, bundle)
    run.results[0].analysis.findings[0].supporting[0].quote = "invented citation"
    data = run.model_dump_json().encode()
    (path / "investigation.json").write_bytes(data)
    manifest = json.loads((path / "manifest.json").read_text())
    manifest["files"]["investigation.json"] = artifact_digest(data)
    (path / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="unverifiable citation"):
        verify_artifacts(path)


async def test_manifest_payload_set(bundle):
    run = await investigate(bundle, DemoBackend(EXAMPLE / "demo-responses.json"), mode="demo")
    with pytest.raises(ValueError, match="incomplete"):
        build_manifest({"report.md": b"only one file"}, run)


def test_symlink_and_unsafe_artifact_names(tmp_path):
    target = tmp_path / "outside.txt"
    target.write_text("outside")
    (tmp_path / "report.md").symlink_to(target)
    with pytest.raises(ValueError, match="symlink"):
        read_artifact(tmp_path, "report.md")
    with pytest.raises(ValueError, match="unexpected"):
        read_artifact(tmp_path, "../outside.txt")


async def test_write_failure_cleanup(bundle, tmp_path, monkeypatch):
    run = await investigate(bundle, DemoBackend(EXAMPLE / "demo-responses.json"), mode="demo")
    original_open = Path.open

    def fail_on_second(path, *args, **kwargs):
        if path.name == "investigation.json":
            raise OSError("simulated disk failure")
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", fail_on_second)
    with pytest.raises(OSError, match="disk failure"):
        write_artifacts(tmp_path / "failed", run, bundle)
    assert not (tmp_path / "failed").exists()


async def test_payload_mismatched_bundle(bundle):
    run = await investigate(bundle, DemoBackend(EXAMPLE / "demo-responses.json"), mode="demo")
    changed = bundle.model_copy(deep=True)
    changed.evidence[0].text += " updated"
    with pytest.raises(ValueError, match="fingerprint"):
        artifact_payloads(run, changed)


def test_markdown_escapes():
    escaped = inline("[click](https://invalid.test)\n<script>*bold*")
    assert escaped.startswith(r"\[click\]")
    assert "<script>" not in escaped
    assert "\n" not in escaped
    assert r"\*bold\*" in escaped
