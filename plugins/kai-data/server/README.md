# warehouse-mcp

MCP server for the [warehouse-agent](https://github.com/KaiGrindelwald/warehouse-agent) retail warehouse. Any MCP client gets schema discovery, policy search and guarded read-only SQL, with the same safety layers the agent uses.

| Tool | What it does |
| --- | --- |
| `list_tables` | Tables, descriptions, row counts |
| `describe_table` | Columns with meanings, join paths, sample values; PII columns marked restricted |
| `find_tables` | Hybrid BM25 + vector search over table descriptions, then join expansion |
| `search_policies` | Business-rule passages (metric definitions, fiscal calendar, governance) with citations |
| `run_query` | One SELECT through the sqlglot AST guard, on a read-only DuckDB connection |

Resources: `warehouse://schema`, `warehouse://policies/{doc_id}`. Prompt: `answer_business_question`.

Safety layers, outermost first: the AST guard (SELECT only; no file, network or extension functions; PII columns, whole-row reads and `COLUMNS()` rejected; LIMIT enforced) → a read-only connection with external access disabled → temp views that drop PII columns, so a guard bypass still reads nothing → a query timeout → a per-call row cap and cell clipping. Every query and its outcome (ok, blocked, error) is appended to a JSONL audit log. All tools carry `readOnlyHint`.

The warehouse is opened lazily on the first tool call, so the MCP handshake never waits on the ~30 s first-run data generation. `warehouse-mcp --prepare` does that generation up front.

```bash
uvx --python 3.12 --from . warehouse-mcp --prepare      # once
uvx --python 3.12 --from . warehouse-mcp                # stdio
uvx --python 3.12 --from . warehouse-mcp --http         # streamable HTTP on 127.0.0.1:8765
pip install -e ".[dev]" && pytest -q                    # 15 tests: in-memory MCP client + a real stdio session
```

Configuration: `WAREHOUSE_DB`, `WAREHOUSE_MCP_AUDIT`, `WAREHOUSE_MCP_EMBEDDER` (`hashing` default, `auto` for bge-small).
