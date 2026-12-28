"""warehouse-mcp: the warehouse-agent data warehouse as an MCP server.

Any MCP client (Claude Code, Claude Desktop, an IDE) gets five tools:

    list_tables      what exists, with row counts
    describe_table   columns, meanings, join paths, sample values
    find_tables      which tables a question needs (hybrid BM25 + vector search)
    search_policies  business rules and metric definitions, with citations
    run_query        one read-only SELECT through the same guard the agent uses

plus resources for the full policy documents and the rendered schema, and a
prompt that walks a client through answering a business question.

Safety is the warehouse-agent's, unchanged and layered: the sqlglot AST guard
(SELECT only, no file or network functions, PII columns and whole-row reads
rejected, LIMIT enforced), then a read-only DuckDB connection with external
access disabled and PII columns removed by views, then a timeout. The server
adds a per-call row cap and a JSONL audit log of every query and its outcome.
"""
from __future__ import annotations

import argparse
import datetime as dt
import decimal
import json
import logging
import os
import sys
import threading
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any, AsyncIterator

from pydantic import BaseModel, Field

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from warehouse_agent.data.catalog import CATALOG, TABLES
from warehouse_agent.retrieval.embed import get_embedder
from warehouse_agent.retrieval.hybrid import DOCS_DIR, DocIndex, SchemaIndex
from warehouse_agent.sql.executor import ExecutionError, Executor
from warehouse_agent.sql.guard import GuardError

log = logging.getLogger("warehouse_mcp")

READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)
MAX_ROWS_CAP = 500          # per call; the executor itself caps at 1000
CELL_CHARS = 500            # long text cells are clipped so one row can't flood the context


def default_data_dir() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or (Path.home() / ".cache")
    return Path(base) / "warehouse-mcp"


# --------------------------------------------------------------------------- state

@dataclass
class Warehouse:
    executor: Executor
    docs: DocIndex
    schema: SchemaIndex
    samples: dict[str, list[str]]
    row_counts: dict[str, int]
    audit_path: Path | None
    _audit_lock: threading.Lock

    @classmethod
    def open(cls, db_path: Path, audit_path: Path | None, embedder: str = "hashing",
             generate_if_missing: bool = True, timeout_s: float = 10.0) -> "Warehouse":
        if not db_path.exists():
            if not generate_if_missing:
                raise FileNotFoundError(db_path)
            from warehouse_agent.data.generate import generate
            log.info("no warehouse at %s; generating it (about 30 s, once)", db_path)
            db_path.parent.mkdir(parents=True, exist_ok=True)
            generate(db_path)
        ex = Executor(db_path, timeout_s=timeout_s, max_rows=1000)
        emb = get_embedder(embedder)
        counts = {t.name: ex.con.execute(f'SELECT count(*) FROM "{t.name}"').fetchone()[0] for t in CATALOG}
        if audit_path:
            audit_path.parent.mkdir(parents=True, exist_ok=True)
        return cls(ex, DocIndex(emb, DOCS_DIR, backend="exact"), SchemaIndex(emb), _samples(ex),
                   counts, audit_path, threading.Lock())

    def audit(self, **record: Any) -> None:
        if not self.audit_path:
            return
        record = {"ts": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), **record}
        with self._audit_lock, self.audit_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, default=str) + "\n")


def _samples(ex: Executor) -> dict[str, list[str]]:
    """Distinct values of low-cardinality text columns (never PII), so a client filters
    on 'Laptop' rather than guessing 'laptops'."""
    out: dict[str, list[str]] = {}
    for t in CATALOG:
        for c in t.columns:
            if c.type != "VARCHAR" or c.pii:
                continue
            rows = ex.con.execute(
                f'SELECT DISTINCT "{c.name}" FROM "{t.name}" WHERE "{c.name}" IS NOT NULL LIMIT 16').fetchall()
            if 0 < len(rows) <= 15:
                out[f"{t.name}.{c.name}"] = sorted(str(r[0]) for r in rows)
    return out


def _json_cell(v: Any) -> Any:
    if isinstance(v, (dt.date, dt.datetime, dt.time)):
        return v.isoformat()
    if isinstance(v, decimal.Decimal):
        return float(v)
    if isinstance(v, float):
        return round(v, 6)
    if isinstance(v, str) and len(v) > CELL_CHARS:
        return v[:CELL_CHARS] + "…"
    return v


class LazyWarehouse:
    """Opens the warehouse once, on first use, from whichever thread asks first."""

    def __init__(self, factory) -> None:
        self._factory, self._wh, self._lock = factory, None, threading.Lock()

    def get(self) -> Warehouse:
        if self._wh is None:
            with self._lock:
                if self._wh is None:
                    try:
                        self._wh = self._factory()
                    except Exception as e:   # surface setup problems as a readable tool error
                        raise ToolError(f"warehouse unavailable: {e}") from e
        return self._wh


def open_default(db_path: Path | None = None, audit_path: Path | None = None,
                 embedder: str | None = None) -> Warehouse:
    data = default_data_dir()
    return Warehouse.open(
        db_path or Path(os.environ.get("WAREHOUSE_DB", data / "warehouse.duckdb")),
        audit_path if audit_path is not None else Path(os.environ.get("WAREHOUSE_MCP_AUDIT", data / "audit.jsonl")),
        embedder or os.environ.get("WAREHOUSE_MCP_EMBEDDER", "hashing"),
    )


# --------------------------------------------------------------------------- output models

class TableSummary(BaseModel):
    name: str
    description: str
    rows: int


class TableList(BaseModel):
    tables: list[TableSummary]


class ColumnInfo(BaseModel):
    name: str
    type: str
    description: str
    restricted: bool = Field(description="PII: blocked by the guard, not selectable")
    sample_values: list[str] | None = None


class TableDetail(BaseModel):
    name: str
    description: str
    rows: int
    columns: list[ColumnInfo]
    joins: list[str]


class TableMatches(BaseModel):
    tables: list[str] = Field(description="Best match first, plus tables needed to join them")
    note: str


class Passage(BaseModel):
    citation: str = Field(description="doc_id > section; cite this when you use the passage")
    doc_id: str
    section: str
    text: str


class PolicyHits(BaseModel):
    passages: list[Passage]


class QueryResult(BaseModel):
    sql_executed: str = Field(description="The SQL actually run, after the guard added a LIMIT if needed")
    columns: list[str]
    rows: list[list[Any]]
    row_count: int
    truncated: bool = Field(description="True if more rows existed than were returned")
    elapsed_ms: float


# --------------------------------------------------------------------------- server

def build_server(db_path: Path | None = None, audit_path: Path | None = None,
                 embedder: str | None = None, warehouse: Warehouse | None = None) -> MCPServer:
    """Construct the server. Tests pass a ready `warehouse`; normal runs open it lazily."""

    @asynccontextmanager
    async def lifespan(_server: MCPServer) -> AsyncIterator[LazyWarehouse]:
        # Opened on the first tool call, not here: a first run may need ~30 s to generate
        # the warehouse, and the client's MCP handshake must not wait for that.
        yield LazyWarehouse(lambda: warehouse or open_default(db_path, audit_path, embedder))

    mcp = MCPServer(
        "warehouse",
        title="Lumen retail warehouse",
        version="0.1.0",
        instructions=(
            "Read-only access to a retail data warehouse (sales, returns, shipments, support tickets) "
            "and its business-policy documents. Workflow: find_tables or list_tables, then "
            "describe_table for exact column names and values, then search_policies for any metric "
            "definition or business rule the question depends on, then run_query. Fiscal periods come "
            "from dim_date (FY starts 1 October). Customer email and phone are PII and cannot be queried. "
            "Always show the SQL you ran and cite policy passages you relied on."
        ),
        lifespan=lifespan,
    )

    def wh(ctx: Context) -> Warehouse:
        return ctx.request_context.lifespan_context.get()

    @mcp.tool(annotations=READ_ONLY)
    def list_tables(ctx: Context) -> TableList:
        """List every table in the warehouse with its description and row count."""
        w = wh(ctx)
        return TableList(tables=[TableSummary(name=t.name, description=t.description, rows=w.row_counts[t.name])
                                 for t in CATALOG])

    @mcp.tool(annotations=READ_ONLY)
    def describe_table(table: Annotated[str, Field(description="Table name, e.g. fact_sales")],
                       ctx: Context) -> TableDetail:
        """Columns of one table with types, meanings, join paths and sample values of
        low-cardinality text columns. Restricted (PII) columns are listed but cannot be queried."""
        w = wh(ctx)
        t = TABLES.get(table.strip().lower())
        if t is None:
            raise ToolError(f"unknown table {table!r}; tables: {', '.join(TABLES)}")
        cols = [ColumnInfo(name=c.name, type=c.type, description=c.description, restricted=c.pii,
                           sample_values=None if c.pii else w.samples.get(f"{t.name}.{c.name}"))
                for c in t.columns]
        return TableDetail(name=t.name, description=t.description, rows=w.row_counts[t.name],
                           columns=cols, joins=list(t.joins))

    @mcp.tool(annotations=READ_ONLY)
    def find_tables(question: Annotated[str, Field(description="The business question in plain words")],
                    ctx: Context,
                    k: Annotated[int, Field(ge=1, le=9, description="How many tables to rank before join expansion")] = 4,
                    ) -> TableMatches:
        """Rank the tables a question needs (BM25 + vector search over table descriptions,
        fused with reciprocal rank fusion), then add the tables required to join them."""
        w = wh(ctx)
        rules = "\n".join(h.chunk.text for h in w.docs.search(question, 3))
        tables = w.schema.search(question, k, rules)
        return TableMatches(tables=tables, note="Call describe_table on each before writing SQL.")

    @mcp.tool(annotations=READ_ONLY)
    def search_policies(query: Annotated[str, Field(description="What rule or definition you need, e.g. 'net revenue definition'")],
                        ctx: Context,
                        k: Annotated[int, Field(ge=1, le=10)] = 4) -> PolicyHits:
        """Search the business-policy documents (metric definitions, fiscal calendar, returns,
        shipping SLAs, data governance...) and return the best passages with citations."""
        w = wh(ctx)
        hits = w.docs.search(query, k)
        return PolicyHits(passages=[Passage(citation=f"{h.chunk.doc_id} > {h.chunk.section or 'intro'}",
                                            doc_id=h.chunk.doc_id, section=h.chunk.section or "intro",
                                            text=h.chunk.text) for h in hits])

    @mcp.tool(annotations=READ_ONLY)
    def run_query(sql: Annotated[str, Field(description="One DuckDB SELECT statement")],
                  ctx: Context,
                  max_rows: Annotated[int, Field(ge=1, le=MAX_ROWS_CAP, description="Rows to return")] = 100,
                  ) -> QueryResult:
        """Run one read-only SELECT against the warehouse. The query passes the warehouse
        guard first: SELECT only, no file or network functions, no PII columns or whole-row
        reads, and a LIMIT is added if missing. Rejections explain why, so fix and retry."""
        w = wh(ctx)
        t0 = time.perf_counter()
        try:
            res = w.executor.run(sql)
        except GuardError as e:
            w.audit(sql=sql, outcome="blocked", reason=str(e))
            raise ToolError(f"blocked by the SQL guard: {e}") from e
        except ExecutionError as e:
            w.audit(sql=sql, outcome="error", reason=str(e))
            raise ToolError(f"query failed: {e}") from e
        rows = [[_json_cell(v) for v in r] for r in res.rows[:max_rows]]
        truncated = res.truncated or len(res.rows) > max_rows
        w.audit(sql=res.sql, outcome="ok", rows=len(rows), truncated=truncated,
                ms=round((time.perf_counter() - t0) * 1000, 1))
        return QueryResult(sql_executed=res.sql, columns=res.columns, rows=rows, row_count=len(rows),
                           truncated=truncated, elapsed_ms=round(res.elapsed_ms, 1))

    # ----------------------------------------------------------------------- resources

    @mcp.resource("warehouse://schema", mime_type="text/markdown")
    def schema_resource() -> str:
        """Every table and (non-restricted) column, as markdown."""
        lines = []
        for t in CATALOG:
            lines.append(f"## {t.name}\n{t.description}\n")
            lines += [f"- `{c.name}` {c.type}: {c.description}" + (" (restricted)" if c.pii else "")
                      for c in t.columns]
            if t.joins:
                lines.append("- joins: " + "; ".join(t.joins))
            lines.append("")
        return "\n".join(lines)

    @mcp.resource("warehouse://policies/{doc_id}", mime_type="text/markdown")
    def policy_resource(doc_id: str) -> str:
        """One business-policy document in full."""
        names = {p.stem: p for p in Path(DOCS_DIR).glob("*.md")}
        if doc_id not in names:
            raise ToolError(f"unknown policy {doc_id!r}; available: {', '.join(sorted(names))}")
        return names[doc_id].read_text(encoding="utf-8")

    # ----------------------------------------------------------------------- prompt

    @mcp.prompt()
    def answer_business_question(question: str) -> str:
        """Step-by-step workflow for answering a question from the warehouse."""
        return (
            f"Answer this question from the retail warehouse: {question}\n\n"
            "1. find_tables, then describe_table for each table you will use.\n"
            "2. search_policies for every metric or period in the question (revenue, net revenue, "
            "fiscal quarter, return rate...). Use the documented definition, not a guess.\n"
            "3. run_query with one SELECT. If the guard rejects it, read the reason and fix it.\n"
            "4. Answer in one or two sentences with the numbers, then show the SQL and cite the "
            "policy passages you used. If the data cannot answer the question, say so."
        )

    return mcp


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="warehouse-mcp", description=__doc__.splitlines()[0])
    ap.add_argument("--db", type=Path, help="DuckDB file (default: $WAREHOUSE_DB or ~/.cache/warehouse-mcp)")
    ap.add_argument("--audit", type=Path, help="JSONL audit log path")
    ap.add_argument("--embedder", choices=["hashing", "auto"], help="'auto' uses bge-small if installed")
    ap.add_argument("--http", action="store_true", help="serve streamable HTTP instead of stdio")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--prepare", action="store_true",
                    help="generate the warehouse and build indexes, then exit (run once after install)")
    args = ap.parse_args(argv)
    # stdout carries the MCP protocol on stdio; logs go to stderr
    logging.basicConfig(level=logging.INFO, stream=sys.stderr, format="%(name)s: %(message)s")
    if args.prepare:
        w = open_default(args.db, args.audit, args.embedder)
        print(f"warehouse ready: {sum(w.row_counts.values()):,} rows in {len(w.row_counts)} tables",
              file=sys.stderr)
        return
    server = build_server(args.db, args.audit, args.embedder)
    if args.http:
        server.run(transport="streamable-http", host=args.host, port=args.port)
    else:
        server.run()


if __name__ == "__main__":
    main()
