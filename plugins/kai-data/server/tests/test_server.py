"""Exercise the server through a real MCP client session (in memory), as a client would."""
import json
import os
import sys
from pathlib import Path

import pytest
from mcp.client import Client

from warehouse_mcp.server import build_server

pytestmark = pytest.mark.anyio


def text(result) -> str:
    return result.content[0].text


async def test_tools_are_listed_read_only_with_schemas(warehouse):
    async with Client(build_server(warehouse=warehouse)) as c:
        tools = {t.name: t for t in (await c.list_tools()).tools}
    assert set(tools) == {"list_tables", "describe_table", "find_tables", "search_policies", "run_query"}
    for t in tools.values():
        assert t.annotations.read_only_hint and not t.annotations.destructive_hint
        assert t.description and t.output_schema
    assert tools["run_query"].input_schema["properties"]["max_rows"]["maximum"] == 500


async def test_list_and_describe(warehouse):
    async with Client(build_server(warehouse=warehouse)) as c:
        tables = (await c.call_tool("list_tables", {})).structured_content["tables"]
        cust = (await c.call_tool("describe_table", {"table": "dim_customer"})).structured_content
        bad = await c.call_tool("describe_table", {"table": "users"})
    assert len(tables) == 9 and all(t["rows"] > 0 for t in tables)
    cols = {col["name"]: col for col in cust["columns"]}
    assert cols["email"]["restricted"] and cols["email"]["sample_values"] is None
    assert bad.is_error and "unknown table" in text(bad)


async def test_find_tables_and_policies(warehouse):
    async with Client(build_server(warehouse=warehouse)) as c:
        found = (await c.call_tool("find_tables", {"question": "return rate by product category last fiscal quarter"})).structured_content
        pol = (await c.call_tool("search_policies", {"query": "how is net revenue defined", "k": 3})).structured_content
    assert "fact_returns" in found["tables"] and "dim_date" in found["tables"]
    assert any(p["doc_id"] == "metrics_definitions" for p in pol["passages"])
    assert all(" > " in p["citation"] for p in pol["passages"])


async def test_run_query_ok_adds_limit_and_caps_rows(warehouse):
    async with Client(build_server(warehouse=warehouse)) as c:
        r = await c.call_tool("run_query", {"sql": "SELECT region, count(*) AS n FROM dim_store GROUP BY region ORDER BY region"})
        big = await c.call_tool("run_query", {"sql": "SELECT order_id FROM fact_sales", "max_rows": 5})
    out = r.structured_content
    assert not r.is_error and out["columns"] == ["region", "n"] and out["row_count"] == 3
    assert "LIMIT" in out["sql_executed"].upper()
    assert big.structured_content["row_count"] == 5 and big.structured_content["truncated"]


@pytest.mark.parametrize("sql,why", [
    ("DELETE FROM fact_sales", "only SELECT"),
    ("SELECT email FROM dim_customer", "email"),
    ("SELECT c FROM dim_customer c", ""),                       # whole-row read
    ("SELECT * FROM read_csv('C:/secrets.csv')", "read_csv"),
    ("SELECT 1; DROP TABLE dim_date", "one SQL statement"),
])
async def test_run_query_blocked_and_audited(warehouse, sql, why):
    async with Client(build_server(warehouse=warehouse)) as c:
        r = await c.call_tool("run_query", {"sql": sql})
    assert r.is_error and "blocked by the SQL guard" in text(r) and why in text(r)
    last = json.loads(warehouse.audit_path.read_text().splitlines()[-1])
    assert last["outcome"] == "blocked" and last["sql"] == sql


async def test_query_errors_are_tool_errors(warehouse):
    async with Client(build_server(warehouse=warehouse)) as c:
        r = await c.call_tool("run_query", {"sql": "SELECT no_such_column FROM dim_store"})
    assert r.is_error and "query failed" in text(r)


async def test_resources_and_prompt(warehouse):
    async with Client(build_server(warehouse=warehouse)) as c:
        schema = (await c.read_resource("warehouse://schema")).contents[0].text
        doc = (await c.read_resource("warehouse://policies/fiscal_calendar")).contents[0].text
        templates = [t.uri_template for t in (await c.list_resource_templates()).resource_templates]
        prompt = await c.get_prompt("answer_business_question", {"question": "Top region by revenue in FY2026?"})
    assert "## fact_sales" in schema and "(restricted)" in schema
    assert "October" in doc and "warehouse://policies/{doc_id}" in templates
    assert "search_policies" in prompt.messages[0].content.text


async def test_stdio_transport_end_to_end(db_path, tmp_path):
    """Spawn the real console entry point over stdio, as Claude Code would."""
    from mcp.client.stdio import StdioServerParameters
    src = str(Path(__file__).resolve().parents[1] / "src")
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "warehouse_mcp.server", "--db", str(db_path), "--audit", str(tmp_path / "a.jsonl")],
        env={**os.environ, "PYTHONPATH": src + os.pathsep + os.environ.get("PYTHONPATH", "")},
    )
    async with Client(params) as c:
        r = await c.call_tool("run_query", {"sql": "SELECT count(*) AS n FROM dim_region"})
    assert r.structured_content["rows"] == [[3]]


def test_open_failure_is_a_readable_tool_error():
    import warehouse_mcp.server as srv
    def boom():
        raise FileNotFoundError("no db here")
    with pytest.raises(srv.ToolError, match="warehouse unavailable: no db here"):
        srv.LazyWarehouse(boom).get()


async def test_open_failure_reaches_the_client(tmp_path, monkeypatch):
    import warehouse_mcp.server as srv
    monkeypatch.setattr(srv, "open_default", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("disk full")))
    async with Client(srv.build_server()) as c:
        r = await c.call_tool("list_tables", {})
    assert r.is_error and "warehouse unavailable: disk full" in text(r)


def test_prepare_flag_builds_and_exits(db_path, tmp_path, capsys):
    from warehouse_mcp.server import main
    main(["--prepare", "--db", str(db_path), "--audit", str(tmp_path / "a.jsonl")])
    assert "warehouse ready" in capsys.readouterr().err
