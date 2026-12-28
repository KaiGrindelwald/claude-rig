# research-mcp

MCP server for reading arXiv papers.

| Tool | What it does |
| --- | --- |
| `search_papers` | arXiv search: free text or field syntax (`ti:`, `au:`, `abs:`, `cat:`), by relevance or newest |
| `get_paper` | Full metadata and abstract, from an id or an abs/pdf URL |
| `get_bibtex` | A BibTeX `@misc` entry with DOI and journal reference when arXiv has them |
| `read_paper` | The PDF as text: outline first, then any section by name, paged by `max_chars` |

Prompt: `triage_paper`.

Behaviour worth knowing:
- One arXiv request every 3 s across all tools, as arXiv's API terms ask (shared async lock).
- Ids are validated against arXiv's two formats before they reach a URL or a filename, so an id can't redirect a request or escape the cache.
- Only arXiv hosts are fetched; redirects are followed manually and re-checked; PDFs are streamed with a 40 MB cap and cached on disk.
- Section splitting recognises numbered headings (`3`, `3.1`, `IV.`) and the usual unnumbered ones (Abstract, References...).

```bash
uvx --python 3.12 --from . research-mcp            # stdio
pip install -e ".[dev]" && pytest -q               # 25 tests, offline: arXiv is replayed from fixtures
```

Configuration: `RESEARCH_MCP_CACHE` (default `~/.cache/research-mcp`).
