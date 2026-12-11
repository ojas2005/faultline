import asyncio
import json
import time
from collections.abc import Callable

from .agents import Backend
from .evidence import EvidenceStore, fingerprint
from .models import Bundle, Investigation


async def investigate(bundle: Bundle, backend: Backend, *, mode: str,
                      event: Callable[[str], None] = lambda _: None) -> Investigation:
    started = time.monotonic()
    store = EvidenceStore(bundle)

    async def run(role, context=""):
        event(f"{role}:started")
        result = await backend.run(role, store, context)
        if result.role != role:
            raise ValueError(f"backend returned wrong role for {role}")
        store.validate(result.analysis)
        event(f"{role}:validated")
        return result

    # TaskGroup cancels sibling SDK runs when any investigator fails.
    async with asyncio.TaskGroup() as group:
        tasks = [group.create_task(run(role))
                 for role in ("telemetry", "changes", "dependencies")]
    results = [task.result() for task in tasks]
    context = json.dumps([r.model_dump(mode="json") for r in results])
    results.append(await run("skeptic", context))
    return Investigation(title=bundle.title, mode=mode, bundle_sha256=fingerprint(bundle),
                         results=results, elapsed_seconds=round(time.monotonic() - started, 3))
