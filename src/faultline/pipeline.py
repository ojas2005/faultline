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
