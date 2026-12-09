"""Only the supplied bundle is accessible to the agents."""

import json

from claude_agent_sdk import create_sdk_mcp_server, tool

from .evidence import EvidenceStore


def tool_response(value, *, error: bool = False) -> dict:
    response = {"content": [{"type": "text", "text": json.dumps(value)}]}
    if error:
        response["isError"] = True
    return response
