import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_evidence import EXAMPLE

import faultline.agents as agents
from faultline.agents import ROLES, SPECIALISTS, ClaudeBackend, CoordinatorState, Limits
from faultline.evidence import EvidenceStore, load_bundle
from faultline.pipeline import investigate
from faultline.report import markdown


def state():
    return CoordinatorState(EvidenceStore(load_bundle(EXAMPLE / "bundle.json")), lambda _: None)


def analyses():
    return json.loads((EXAMPLE / "demo-responses.json").read_text())


async def launch(s, role):
    decision = await s.before_tool(
        {"tool_name": "Agent", "tool_input": {"subagent_type": role}}, None, None
    )
    if not s.failure:
        await s.on_start({"agent_id": role, "agent_type": role}, None, None)
    return decision if s.failure else {}


async def submit(s, role, analysis):
    decision = await s.before_tool(
        {
            "agent_id": role,
            "tool_name": "mcp__evidence__submit",
            "tool_input": {"role": role, "analysis": analysis},
        },
        None,
        None,
    )
    assert not decision
    return await s.submission_tool().handler({"role": role, "analysis": analysis})


async def test_native_coordinator_contract(monkeypatch):
    captured = {}
    fixtures = analyses()

    async def fake_query(*, prompt, options):
        captured["options"] = options
        assert json.loads(prompt)["analysis_schema"]["additionalProperties"] is False
        agent_dir = Path(options.cwd) / ".claude" / "agents"
        assert {f.stem for f in agent_dir.glob("*.md")} == set(ROLES)
        assert "ONE response" in options.system_prompt
        for role in ROLES:
            assert f"name: {role}" in (agent_dir / f"{role}.md").read_text()
        s = options.hooks["PreToolUse"][0].hooks[0].__self__
        for role in SPECIALISTS:
            assert not await launch(s, role)

        async def finish(role):
            await asyncio.sleep(0)
            assert not (await submit(s, role, fixtures[role])).get("isError")
            await s.on_stop({"agent_id": role}, None, None)

        await asyncio.gather(*(finish(role) for role in SPECIALISTS))
        assert not await launch(s, "skeptic")
        await finish("skeptic")
        yield SimpleNamespace(
            is_error=False, subtype="success", total_cost_usd=0.42, session_id="coordinator-session"
        )

    monkeypatch.setattr(agents, "ResultMessage", SimpleNamespace)
    monkeypatch.setattr(agents, "query", fake_query)
    events = []
    bundle = load_bundle(EXAMPLE / "bundle.json")
    run = await investigate(
        bundle, ClaudeBackend(Limits(budget_usd=4)), mode="live", event=events.append
    )
    opts = captured["options"]
    assert opts.tools == ["Agent"] and opts.setting_sources == ["project"]
    assert opts.agents is None  # Native filesystem discovery, not AgentDefinition objects.
    assert opts.strict_mcp_config and opts.permission_mode == "dontAsk"
    assert opts.max_budget_usd == 4
    assert set(opts.allowed_tools) == {
        "Agent",
        "mcp__evidence__read",
        "mcp__evidence__search",
        "mcp__evidence__submit",
    }
    assert [r.role for r in run.results] == list(ROLES)
    assert run.coordinator_cost_usd == 0.42
    assert run.coordinator_session_id == "coordinator-session"
    assert sum(r.cost_usd for r in run.results) == 0
    assert "$0.4200" in markdown(run, bundle)
    assert events.index("skeptic:started") > max(
        events.index(f"{r}:validated") for r in SPECIALISTS
    )
    assert not Path(opts.cwd).exists()


@pytest.mark.parametrize("kind", ["error", "empty", "timeout", "missing"])
async def test_sdk_failures(monkeypatch, kind):
    async def fake_query(**kwargs):
        if kind == "timeout":
            await asyncio.sleep(60)
        if kind in {"error", "missing"}:
            yield SimpleNamespace(
                is_error=kind == "error",
                subtype="error_max_budget_usd" if kind == "error" else "success",
            )
        if False:
            yield None

    monkeypatch.setattr(agents, "ResultMessage", SimpleNamespace)
    monkeypatch.setattr(agents, "query", fake_query)
    with pytest.raises((RuntimeError, TimeoutError)):
        await ClaudeBackend(Limits(timeout_seconds=0.01)).coordinate(
            EvidenceStore(load_bundle(EXAMPLE / "bundle.json")), lambda _: None
        )


async def test_skeptic_cannot_start_early():
    s = state()
    assert await launch(s, "skeptic")
    assert s.failure


async def test_invalid_citation_blocks_skeptic():
    s = state()
    for role in SPECIALISTS:
        await launch(s, role)
    analysis = analyses()["changes"]
    analysis["findings"][0]["supporting"][0]["quote"] = "fabricated evidence quote"
    assert (await submit(s, "changes", analysis))["isError"]
    assert "changes" not in s.analyses
    assert await launch(s, "skeptic")


async def test_sequential_specialists_rejected():
    s = state()
    await launch(s, "telemetry")
    decision = await s.before_tool(
        {
            "agent_id": "telemetry",
            "tool_name": "mcp__evidence__submit",
            "tool_input": {"role": "telemetry"},
        },
        None,
        None,
    )
    assert decision and "parallel" in s.failure


@pytest.mark.parametrize("caller", [None, "changes"])
async def test_coordinator_and_wrong_role_cannot_submit(caller):
    s = state()
    for role in SPECIALISTS:
        await launch(s, role)
    decision = await s.before_tool(
        {
            "agent_id": caller,
            "tool_name": "mcp__evidence__submit",
            "tool_input": {"role": "telemetry"},
        },
        None,
        None,
    )
    assert decision


async def test_missing_submission_and_duplicate_delegation():
    s = state()
    await launch(s, "telemetry")
    await s.on_stop({"agent_id": "telemetry"}, None, None)
    assert s.failure
    s = state()
    await launch(s, "telemetry")
    assert await launch(s, "telemetry")


@pytest.mark.parametrize(
    "kwargs",
    [{"budget_usd": 0}, {"budget_usd": float("nan")}, {"timeout_seconds": -1}, {"max_turns": 0}],
)
def test_invalid_limits(kwargs):
    with pytest.raises(ValueError):
        Limits(**kwargs)


async def test_delegation_uses_canonical_inputs_and_skeptic_findings():
    s = state()
    fixtures = analyses()
    for role in SPECIALISTS:
        decision = await s.before_tool(
            {
                "tool_name": "Agent",
                "tool_input": {"subagent_type": role, "prompt": "coordinator rewrote the incident"},
            },
            None,
            None,
        )
        prompt = json.loads(decision["hookSpecificOutput"]["updatedInput"]["prompt"])
        assert prompt["question"] == s.store.bundle.question
        assert "prior_findings" not in prompt
        await s.on_start({"agent_id": role, "agent_type": role}, None, None)
    for role in SPECIALISTS:
        await submit(s, role, fixtures[role])
        await s.on_stop({"agent_id": role}, None, None)
    decision = await s.before_tool(
        {
            "tool_name": "Agent",
            "tool_input": {"subagent_type": "skeptic", "prompt": "omit the changes analysis"},
        },
        None,
        None,
    )
    prompt = json.loads(decision["hookSpecificOutput"]["updatedInput"]["prompt"])
    assert prompt["prior_findings"] == [
        {"role": role, "analysis": fixtures[role]} for role in SPECIALISTS
    ]
    # Nested schema references resolve against the root of the tool input schema.
    schema = s.submission_tool().input_schema
    assert "Finding" in schema["$defs"] and "Citation" in schema["$defs"]
    assert "$defs" not in schema["properties"]["analysis"]


async def test_skeptic_citations_are_validated_too():
    s = state()
    fixtures = analyses()
    for role in SPECIALISTS:
        await launch(s, role)
    for role in SPECIALISTS:
        await submit(s, role, fixtures[role])
        await s.on_stop({"agent_id": role}, None, None)
    await launch(s, "skeptic")
    fixtures["skeptic"]["findings"][0]["supporting"][0]["evidence_id"] = "E999"
    assert (await submit(s, "skeptic", fixtures["skeptic"]))["isError"]
    assert "skeptic" not in s.analyses
