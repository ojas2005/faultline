import asyncio
from types import SimpleNamespace

import pytest
from test_evidence import EXAMPLE

import faultline.agents as agents
from faultline.agents import ClaudeBackend, Limits
from faultline.demo import DemoBackend
from faultline.evidence import EvidenceStore, load_bundle


async def test_sdk_contract_and_tool_restrictions(monkeypatch):
    store = EvidenceStore(load_bundle(EXAMPLE / "bundle.json"))
    fixture = await DemoBackend(EXAMPLE / "demo-responses.json").run("changes", store, "")
    captured = {}

    async def fake_query(*, prompt, options):
        captured["options"] = options
        yield SimpleNamespace(
            is_error=False,
            subtype="success",
            structured_output=fixture.analysis.model_dump(),
            total_cost_usd=0.02,
            session_id="test-session",
        )

    monkeypatch.setattr(agents, "ResultMessage", SimpleNamespace)
    monkeypatch.setattr(agents, "query", fake_query)
    result = await ClaudeBackend(Limits(budget_usd=4)).run("changes", store, "")
    opts = captured["options"]
    assert opts.tools == [] and opts.setting_sources == []
    assert opts.strict_mcp_config is True
    assert opts.permission_mode == "dontAsk" and opts.max_budget_usd == 1
    assert opts.output_format["schema"]["additionalProperties"] is False
    assert set(opts.allowed_tools) == {"mcp__evidence__read", "mcp__evidence__search"}
    assert result.cost_usd == 0.02


@pytest.mark.parametrize("kind", ["error", "empty", "timeout"])
async def test_sdk_failures(monkeypatch, kind):
    async def fake_query(**kwargs):
        if kind == "timeout":
            await asyncio.sleep(60)
        if kind == "error":
            yield SimpleNamespace(is_error=True, subtype="error_max_budget_usd")
        if False:
            yield None

    monkeypatch.setattr(agents, "ResultMessage", SimpleNamespace)
    monkeypatch.setattr(agents, "query", fake_query)
    with pytest.raises((RuntimeError, TimeoutError)):
        await ClaudeBackend(Limits(timeout_seconds=0.01)).run(
            "changes", EvidenceStore(load_bundle(EXAMPLE / "bundle.json")), ""
        )


@pytest.mark.parametrize(
    "kwargs",
    [{"budget_usd": 0}, {"budget_usd": float("nan")}, {"timeout_seconds": -1}, {"max_turns": 0}],
)
def test_invalid_limits(kwargs):
    with pytest.raises(ValueError):
        Limits(**kwargs)
