"""Regenerate the suite-wide MCP mocks for kai-data's evals from the real server.

    python scripts/make_eval_mocks.py --db ~/.cache/warehouse-mcp/warehouse.duckdb

Writes ../evals/mocks/warehouse/: _tools.json (the real tools/list, so mocked tools keep
their real descriptions and schemas), list_tables.md, find_tables.md, search_policies.md,
and describe_table.md with one fixture per table. Case-specific run_query answers live in
each case's own mocks/ directory.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

import anyio
from mcp.client import Client

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from warehouse_mcp.server import Warehouse, build_server  # noqa: E402
from warehouse_agent.data.catalog import CATALOG  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "evals" / "mocks" / "warehouse"


async def main(db: Path) -> None:
    wh = Warehouse.open(db, Path(tempfile.mkdtemp()) / "audit.jsonl")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "fixtures").mkdir(exist_ok=True)
    async with Client(build_server(warehouse=wh)) as c:
        tools = await c.list_tools()
        (OUT / "_tools.json").write_text(json.dumps(
            {"tools": [t.model_dump(by_alias=True, exclude_none=True, mode="json") for t in tools.tools]}, indent=2))

        async def body(name, args):
            r = await c.call_tool(name, args)
            return json.dumps(r.structured_content, indent=1, ensure_ascii=False)

        (OUT / "list_tables.md").write_text(await body("list_tables", {}) + "\n")
        for t in CATALOG:
            (OUT / "fixtures" / f"{t.name}.json").write_text(await body("describe_table", {"table": t.name}) + "\n")
        (OUT / "describe_table.md").write_text(
            "---\nexpect:\n  table: /^[a-z_]{3,30}$/\n---\n\n{{file:fixtures/{input.table}.json}}\n")
        found = await body("find_tables", {"question": "net revenue by region for a fiscal quarter"})
        (OUT / "find_tables.md").write_text("---\nexpect:\n  question: string\n---\n\n" + found + "\n")
        a = (await c.call_tool("search_policies", {"query": "net revenue definition refunds", "k": 3})).structured_content
        b = (await c.call_tool("search_policies", {"query": "fiscal quarter Q1 months", "k": 2})).structured_content
        c2 = (await c.call_tool("search_policies", {"query": "return rate definition units returned", "k": 2})).structured_content
        d = (await c.call_tool("search_policies", {"query": "PII restricted columns email phone data governance", "k": 2})).structured_content
        seen, passages = set(), []
        for p in a["passages"] + b["passages"] + c2["passages"] + d["passages"]:
            if p["citation"] not in seen:
                seen.add(p["citation"]); passages.append(p)
        (OUT / "search_policies.md").write_text(
            "---\nexpect:\n  query: string\n---\n\n" + json.dumps({"passages": passages}, indent=1, ensure_ascii=False) + "\n")
    print(f"wrote mocks to {OUT}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, required=True)
    anyio.run(main, ap.parse_args().db)
