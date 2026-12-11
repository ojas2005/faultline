import asyncio
import json
from pathlib import Path

from .models import AgentResult, Analysis


class DemoBackend:
    """Replay explicit synthetic fixtures; never represents a Claude call."""

    def __init__(self, responses: Path):
        self.responses = json.loads(responses.read_text())

    async def run(self, role, store, context):
        await asyncio.sleep(0)
        return AgentResult(
            role=role,
            analysis=Analysis.model_validate(self.responses[role]),
            cost_usd=0,
            session_id=None,
        )
