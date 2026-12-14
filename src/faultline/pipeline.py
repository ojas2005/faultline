import asyncio
import json
import time
from collections.abc import Callable

from .agents import Backend, ClaudeBackend
from .evidence import EvidenceStore, fingerprint
from .models import AgentResult, Bundle, Investigation

SPECIALISTS = ("telemetry", "changes", "dependencies")


async def run_stage(
    role: str, store: EvidenceStore, backend: Backend, context: str, event: Callable[[str], None]
) -> AgentResult:
    event(f"{role}:started")
    result = await backend.run(role, store, context)
    if result.role != role:
        raise ValueError(f"backend returned wrong role for {role}")
    store.validate(result.analysis)
    event(f"{role}:validated")
    return result


async def run_specialists(
    store: EvidenceStore, backend: Backend, event: Callable[[str], None]
) -> list[AgentResult]:
    async with asyncio.TaskGroup() as group:
        tasks = [
            group.create_task(run_stage(role, store, backend, "", event)) for role in SPECIALISTS
        ]
    return [task.result() for task in tasks]


def skeptic_context(results: list[AgentResult]) -> str:
    # Billing/session metadata has no bearing on causal review.
    return json.dumps(
        [{"role": r.role, "analysis": r.analysis.model_dump(mode="json")} for r in results]
    )


async def investigate(
    bundle: Bundle, backend: Backend, *, mode: str, event: Callable[[str], None] = lambda _: None
) -> Investigation:
    if mode not in {"demo", "live"}:
        raise ValueError("mode must be demo or live")
    started = time.monotonic()
    store = EvidenceStore(bundle)
    if isinstance(backend, ClaudeBackend):
        results = await backend.coordinate(store, event)
    else:
        results = await run_specialists(store, backend, event)
        results.append(await run_stage("skeptic", store, backend, skeptic_context(results), event))
    return Investigation(
        coordinator_cost_usd=backend.cost_usd if isinstance(backend, ClaudeBackend) else 0,
        coordinator_session_id=backend.session_id if isinstance(backend, ClaudeBackend) else None,
        title=bundle.title,
        mode=mode,
        bundle_sha256=fingerprint(bundle),
        results=results,
        elapsed_seconds=round(time.monotonic() - started, 3),
    )
