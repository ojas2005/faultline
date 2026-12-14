import json

from faultline.evidence import EvidenceStore
from faultline.tools import read_tool, search_tool


async def test_search_tool_success(bundle):
    result = await search_tool(EvidenceStore(bundle)).handler({"query": "DB_POOL_MAX"})
    records = json.loads(result["content"][0]["text"])
    assert records[0]["id"] == "E002"
    assert not result.get("isError", False)
