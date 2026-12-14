"""Only the supplied bundle is accessible to the agents."""

import json

from claude_agent_sdk import create_sdk_mcp_server, tool

from .evidence import EvidenceStore


def evidence_server(store: EvidenceStore):
    def response(value):
        return {"content": [{"type": "text", "text": json.dumps(value)}]}

    @tool("search", "Search incident evidence by whitespace-separated terms", {"query": str})
    async def search(args):
        try:
            return response(store.search(args["query"]))
        except ValueError as exc:
            return {**response(str(exc)), "isError": True}

    @tool("read", "Read a complete evidence record by its E-prefixed ID", {"evidence_id": str})
    async def read(args):
        try:
            return response(store.read(args["evidence_id"]))
        except ValueError as exc:
            return {**response(str(exc)), "isError": True}

    return create_sdk_mcp_server(name="evidence", version="1.0.0", tools=[search, read])
