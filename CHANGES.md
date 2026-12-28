# Changes

## Dec 22, 2026: slide decks

- **kai-slides** plugin: `slide-deck` skill.
  - Brief, then an outline with claim titles and a slide budget for approval, then the deck.
  - Marp Markdown in a `kai` theme (HTML, PDF and PPTX through marp-cli), or Beamer.
  - `slidecheck.py`, a slide linter (titles, bullet count and length, code length, images on disk, speaker notes, slide count vs time).
  - `md2pptx.py`, an editable PowerPoint/Google Slides export with real text, images and speaker notes.
  - 12 tests (in CI) and 3 eval cases: outline-first, numbers-from-source, lightning-budget.
- kai-career evals: the hnswlite QPS range in the fixtures is now 0.84-0.97x, matching the committed benchmark.

## Dec 20, 2026: MCP servers, skills and evals

- **kai-data** plugin: `warehouse-mcp`, an MCP server (Python, MCP SDK v2) over the warehouse-agent DuckDB warehouse.
  - Five read-only tools with typed structured output, two resources and a prompt.
  - SQL passes the sqlglot AST guard, then a read-only connection with PII-dropping views, then a timeout and row cap. Every query is written to a JSONL audit log.
  - The warehouse opens lazily, so the MCP handshake never waits on first-run data generation. `--prepare` does that generation up front.
  - Comes with the `warehouse-analyst` skill.
  - 15 tests drive the server through a real MCP client, in memory and over stdio.
- **kai-research** plugin: `research-mcp`, an MCP server for arXiv (search, metadata, BibTeX, section-level PDF reading).
  - Rate-limited to arXiv's terms, validates ids, fetches only from arXiv hosts, and caps PDF size.
  - Comes with the `paper-triage` skill.
  - 25 offline tests (arXiv replayed from fixtures).
- **kai-career** plugin: `resume-tailor` skill with hard no-fabrication rules.
- **Eval suites** for all three skills (8 cases), run with `claude plugin eval` with a no-plugin baseline.
  - MCP tools are mocked. The kai-data mocks are generated from the real server.
  - Both servers were checked end to end by launching them through `uvx` the way the plugins do. The warehouse answer used in the net-revenue eval ($4,308,995.12) matches the real server's output.
- CI: the MCP server test suites and `claude plugin validate` for every plugin run on push. The evals run on manual dispatch.
- install.ps1 installs all four plugins and warns if uv is missing.

## Dec 15, 2026: pre-publish pass

- Added `tests/test_hooks.py` (44 cases). Writing it exposed 5 real gaps, now fixed:
  - `rm -rf ~/` and `rm -fr $HOME/` got past the shell guard, because the trailing slash defeated the pattern.
  - `git push origin +main` (a force push via refspec) wasn't caught.
  - `.env.example` and `.env.sample` were blocked for both reading and editing. They're committed templates. `.env`, `.env.local` and `.env.production` stay blocked.
- `claude plugin validate` passes for the plugin and the marketplace.
- Added an MIT LICENSE and CI.
