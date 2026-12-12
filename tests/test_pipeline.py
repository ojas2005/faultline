import asyncio

import pytest
from test_evidence import EXAMPLE

from faultline.demo import DemoBackend
from faultline.evidence import load_bundle
from faultline.pipeline import investigate
from faultline.report import write_artifacts


async def test_replay_and_artifacts(tmp_path):
    bundle = load_bundle(EXAMPLE / "bundle.json")
    events = []
    run = await investigate(
        bundle, DemoBackend(EXAMPLE / "demo-responses.json"), mode="demo", event=events.append
    )
    assert [r.role for r in run.results] == ["telemetry", "changes", "dependencies", "skeptic"]
    assert events.index("skeptic:started") > max(
        events.index(f"{r}:validated") for r in ("telemetry", "changes", "dependencies")
    )
    out = write_artifacts(tmp_path / "result", run, bundle)
    report = (out / "report.md").read_text()
    assert "**demo**" in report and "rollback" in report and "E003" in report
    assert len(list(out.iterdir())) == 4
    with pytest.raises(FileExistsError):
        write_artifacts(out, run, bundle)
