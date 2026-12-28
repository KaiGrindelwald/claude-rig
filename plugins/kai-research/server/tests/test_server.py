import pytest
from mcp.client import Client

from research_mcp.server import build_server

pytestmark = pytest.mark.anyio


async def test_tools_listed(client):
    async with Client(build_server(client=client)) as c:
        tools = {t.name: t for t in (await c.list_tools()).tools}
    assert set(tools) == {"search_papers", "get_paper", "get_bibtex", "read_paper"}
    assert all(t.annotations.read_only_hint and t.annotations.open_world_hint for t in tools.values())


async def test_search_and_get(client):
    async with Client(build_server(client=client)) as c:
        s = (await c.call_tool("search_papers", {"query": "hnsw", "max_results": 2})).structured_content
        p = (await c.call_tool("get_paper", {"arxiv_id": "https://arxiv.org/abs/1603.09320"})).structured_content
        b = await c.call_tool("get_bibtex", {"arxiv_id": "1603.09320"})
        bad = await c.call_tool("get_paper", {"arxiv_id": "../../etc/passwd"})
    assert s["total_results"] == 137 and s["papers"][0]["arxiv_id"] == "1603.09320v4"
    assert p["doi"] == "10.1109/TPAMI.2018.2889473"
    assert b.content[0].text.startswith("@misc{malkov2016efficient")
    assert bad.is_error and "not an arXiv id" in bad.content[0].text


async def test_read_paper_outline_section_and_paging(client):
    async with Client(build_server(client=client)) as c:
        o = (await c.call_tool("read_paper", {"arxiv_id": "1603.09320"})).structured_content
        intro = (await c.call_tool("read_paper", {"arxiv_id": "1603.09320", "section": "Introduction", "max_chars": 500})).structured_content
        more = (await c.call_tool("read_paper", {"arxiv_id": "1603.09320", "section": "Introduction",
                                                 "max_chars": 500, "offset": intro["next_offset"]})).structured_content
        missing = await c.call_tool("read_paper", {"arxiv_id": "1603.09320", "section": "Proofs"})
    assert o["section"] is None and o["text"].startswith("We present") and o["pages"] >= 1
    assert intro["section"] == "1 Introduction" and len(intro["text"]) == 500 and intro["next_offset"] == 500
    assert more["offset"] == 500 and more["text"] != intro["text"]
    assert missing.is_error and "sections:" in missing.content[0].text


async def test_stdio_entry_point_lists_tools(tmp_path):
    import os, sys
    from pathlib import Path
    from mcp.client.stdio import StdioServerParameters
    src = str(Path(__file__).resolve().parents[1] / "src")
    params = StdioServerParameters(command=sys.executable, args=["-m", "research_mcp.server", "--cache", str(tmp_path)],
                                   env={**os.environ, "PYTHONPATH": src})
    async with Client(params) as c:
        names = {t.name for t in (await c.list_tools()).tools}
    assert "read_paper" in names
