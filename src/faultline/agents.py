import asyncio
import json
import shutil
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from claude_agent_sdk import ClaudeAgentOptions, HookMatcher, ResultMessage, query, tool

from .evidence import EvidenceStore
from .models import AgentResult, Analysis
from .tools import evidence_server, tool_response

SPECIALISTS = ("telemetry", "changes", "dependencies")
ROLES = (*SPECIALISTS, "skeptic")
DEFINITIONS = Path(__file__).with_name("agent_definitions")


@dataclass(frozen=True)
class Limits:
    budget_usd: float = 2.0
    timeout_seconds: float = 180
    max_turns: int = 12
    model: str | None = None

    def __post_init__(self):
        import math

        if (
            not math.isfinite(self.budget_usd)
            or self.budget_usd <= 0
            or not math.isfinite(self.timeout_seconds)
            or self.timeout_seconds <= 0
            or self.max_turns < 1
        ):
            raise ValueError("budget, timeout, and max turns must be positive finite values")


class Backend(Protocol):
    async def run(self, role: str, store: EvidenceStore, context: str) -> AgentResult: ...


class CoordinatorState:
    """Application-owned submissions and ordering; model prose is never report input."""

    def __init__(self, store: EvidenceStore, event: Callable[[str], None]):
        self.store = store
        self.event = event
        self.dispatched: set[str] = set()
        self.started: dict[str, str] = {}
        self.completed: set[str] = set()
        self.analyses: dict[str, Analysis] = {}
        self.failure: str | None = None

    def deny(self, reason: str) -> dict:
        self.failure = reason
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": reason,
            }
        }

    async def before_tool(self, data, tool_use_id, context):
        if self.failure:
            return self.deny(self.failure)
        name, args = data["tool_name"], data["tool_input"]
        role = self.started.get(data.get("agent_id"))
        if name == "Agent":
            target = args.get("subagent_type")
            if role or target not in ROLES or target in self.dispatched:
                return self.deny("Only the coordinator may launch each named agent once")
            if args.get("run_in_background"):
                return self.deny("Agents must finish in the foreground")
            if target == "skeptic" and not set(SPECIALISTS) <= self.completed:
                return self.deny("Skeptic requires three completed, validated specialists")
            self.dispatched.add(target)
            self.event(f"{target}:dispatched")
            # Supply canonical inputs rather than trusting coordinator paraphrases.
            prompt = self.task_input()
            if target == "skeptic":
                prompt["prior_findings"] = [
                    {"role": r, "analysis": self.analyses[r].model_dump(mode="json")}
                    for r in SPECIALISTS
                ]
            return {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "allow",
                    "updatedInput": {**args, "prompt": json.dumps(prompt)},
                }
            }
        elif name == "mcp__evidence__submit":
            if role is None or args.get("role") != role:
                return self.deny("Only a running subagent may submit its own role")
            if role != "skeptic" and not set(SPECIALISTS) <= set(self.started.values()):
                return self.deny("Launch all three specialists in parallel before submission")
        elif name in {"mcp__evidence__search", "mcp__evidence__read"}:
            if role is None:
                return self.deny("Evidence tools are restricted to named subagents")
            self.event(f"{role}:tool:{name.rsplit('__', 1)[-1]}")
        else:
            return self.deny(f"Unexpected tool: {name}")
        return {}

    async def on_start(self, data, tool_use_id, context):
        role = data["agent_type"]
        if role not in self.dispatched or role in self.started.values():
            self.failure = "Unexpected or duplicate subagent start"
        else:
            self.started[data["agent_id"]] = role
            self.event(f"{role}:started")
        return {}

    async def on_stop(self, data, tool_use_id, context):
        role = self.started.get(data["agent_id"])
        if role not in self.analyses:
            self.failure = "Subagent stopped without a validated submission"
        else:
            self.completed.add(role)
            self.event(f"{role}:completed")
        return {}

    def task_input(self) -> dict:
        return {
            "question": self.store.bundle.question,
            "evidence_index": [
                {"id": e.id, "service": e.service, "kind": e.kind}
                for e in self.store.bundle.evidence
            ],
            "analysis_schema": Analysis.model_json_schema(),
        }

    def submission_tool(self):
        analysis_schema = Analysis.model_json_schema()
        definitions = analysis_schema.pop("$defs", {})
        schema = {
            "$defs": definitions,
            "type": "object",
            "properties": {
                "role": {"type": "string", "enum": list(ROLES)},
                "analysis": analysis_schema,
            },
            "required": ["role", "analysis"],
            "additionalProperties": False,
        }

        @tool("submit", "Submit an analysis for schema and exact-quote validation", schema)
        async def submit(args):
            try:
                if self.failure:
                    raise ValueError(self.failure)
                role = args["role"]
                if role not in ROLES or role in self.analyses:
                    raise ValueError("Unexpected or duplicate analysis role")
                if role == "skeptic" and not set(SPECIALISTS) <= self.completed:
                    raise ValueError("Specialists must validate and finish before skeptic")
                analysis = Analysis.model_validate(args["analysis"])
                self.store.validate(analysis)
                self.analyses[role] = analysis
                self.event(f"{role}:validated")
                return tool_response(
                    {"accepted": True, "role": role, "analysis": analysis.model_dump(mode="json")}
                )
            except (ValueError, KeyError) as exc:
                self.failure = str(exc)
                return tool_response(str(exc), error=True)

        return submit


class ClaudeBackend:
    def __init__(self, limits: Limits):
        self.limits = limits
        self.cost_usd = 0.0
        self.session_id: str | None = None

    async def coordinate(
        self, store: EvidenceStore, event: Callable[[str], None]
    ) -> list[AgentResult]:
        state = CoordinatorState(store, event)
        self.cost_usd, self.session_id = 0.0, None
        with tempfile.TemporaryDirectory(prefix="faultline-coordinator-") as workspace:
            # Load only bundled native agents, never arbitrary checkout/user settings.
            target = Path(workspace) / ".claude" / "agents"
            target.mkdir(parents=True)
            for role in ROLES:
                shutil.copyfile(DEFINITIONS / f"{role}.md", target / f"{role}.md")
            options = ClaudeAgentOptions(
                system_prompt=(DEFINITIONS / "coordinator.md").read_text(),
                tools=["Agent"],
                allowed_tools=[
                    "Agent",
                    "mcp__evidence__search",
                    "mcp__evidence__read",
                    "mcp__evidence__submit",
                ],
                mcp_servers={"evidence": evidence_server(store, state.submission_tool())},
                setting_sources=["project"],
                strict_mcp_config=True,
                permission_mode="dontAsk",
                cwd=workspace,
                model=self.limits.model,
                max_turns=self.limits.max_turns,
                max_budget_usd=self.limits.budget_usd,
                env={"CLAUDE_AGENT_SDK_DISABLE_BUILTIN_AGENTS": "1"},
                hooks={
                    "PreToolUse": [HookMatcher(hooks=[state.before_tool])],
                    "SubagentStart": [HookMatcher(hooks=[state.on_start])],
                    "SubagentStop": [HookMatcher(hooks=[state.on_stop])],
                },
            )
            prompt = json.dumps(state.task_input())
            result = None
            async with asyncio.timeout(self.limits.timeout_seconds):
                async for message in query(prompt=prompt, options=options):
                    if state.failure:
                        raise RuntimeError(state.failure)
                    if isinstance(message, ResultMessage):
                        result = message
            if result is None:
                raise RuntimeError("Coordinator ended without a result")
            if result.is_error or result.subtype != "success":
                detail = getattr(result, "result", None) or getattr(result, "errors", None)
                raise RuntimeError(f"Coordinator failed: {result.subtype}: {detail}")
            if state.failure or state.completed != set(ROLES) or set(state.analyses) != set(ROLES):
                raise RuntimeError(state.failure or "Missing completed, validated subagents")
            self.cost_usd = result.total_cost_usd or 0
            self.session_id = result.session_id
            results = []
            for role in ROLES:
                store.validate(state.analyses[role])
                results.append(AgentResult(role=role, analysis=state.analyses[role], cost_usd=0))
            return results
