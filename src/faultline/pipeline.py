import asyncio
import json
import time
from collections.abc import Callable

from .agents import Backend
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
