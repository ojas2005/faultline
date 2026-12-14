"""Only the supplied bundle is accessible to the agents."""

import json

from claude_agent_sdk import create_sdk_mcp_server, tool

from .evidence import EvidenceStore


def tool_response(value, *, error: bool = False) -> dict:
    response = {"content": [{"type": "text", "text": json.dumps(value)}]}
    if error:
        response["isError"] = True
    return response


def search_tool(store: EvidenceStore):
    @tool("search", "Search incident evidence by whitespace-separated terms", {"query": str})
    async def search(args):
        try:
            return tool_response(store.search(args["query"]))
        except ValueError as exc:
            return tool_response(str(exc), error=True)

    return search


def read_tool(store: EvidenceStore):
    @tool("read", "Read a complete evidence record by its E-prefixed ID", {"evidence_id": str})
    async def read(args):
        try:
            return tool_response(store.read(args["evidence_id"]))
        except ValueError as exc:
            return tool_response(str(exc), error=True)

    return read


def evidence_server(store: EvidenceStore, submission_tool=None):
    tools = [search_tool(store), read_tool(store)]
    if submission_tool is not None:
        tools.append(submission_tool)
    return create_sdk_mcp_server(name="evidence", version="1.0.0", tools=tools)
