"""research-mcp: arXiv as MCP tools.

    search_papers   arXiv search (free text or field syntax), newest or most relevant
    get_paper       full metadata and abstract for one id or URL
    get_bibtex      a BibTeX entry, ready to paste into a .bib file
    read_paper      the PDF as text: an outline first, then any section by name

Papers are fetched politely (one arXiv request every 3 s, as arXiv asks), ids
are validated before use, PDFs are size-capped and cached on disk, and long
sections are returned in pages so one call never floods the context window.
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, AsyncIterator, Literal

from pydantic import BaseModel, Field

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from .arxiv import ArxivClient, ArxivError, Paper, bibtex, normalize_id

READ_ONLY_WEB = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)
ABSTRACT_PREVIEW = 600


def default_cache_dir() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or (Path.home() / ".cache")
    return Path(base) / "research-mcp"


class PaperSummary(BaseModel):
    arxiv_id: str
    title: str
    authors: list[str]
    published: str
    primary_category: str
    abstract: str = Field(description=f"First {ABSTRACT_PREVIEW} characters; get_paper has the full text")
    abs_url: str


class SearchResults(BaseModel):
    total_results: int
    returned: int
    papers: list[PaperSummary]


class PaperDetail(BaseModel):
    arxiv_id: str
    title: str
    authors: list[str]
    abstract: str
    published: str
    updated: str
    categories: list[str]
    primary_category: str
    abs_url: str
    pdf_url: str
    doi: str | None
    journal_ref: str | None
    comment: str | None


class OutlineEntry(BaseModel):
    title: str
    chars: int


class PaperText(BaseModel):
    arxiv_id: str
    pages: int
    outline: list[OutlineEntry]
    section: str | None = Field(description="Section returned, or None when only the outline was asked for")
    text: str
    offset: int
    next_offset: int | None = Field(description="Pass as offset to continue this section; None at the end")


def _summary(p: Paper) -> PaperSummary:
    abstract = p.summary if len(p.summary) <= ABSTRACT_PREVIEW else p.summary[:ABSTRACT_PREVIEW].rsplit(" ", 1)[0] + "…"
    return PaperSummary(arxiv_id=p.arxiv_id, title=p.title, authors=p.authors, published=p.published[:10],
                        primary_category=p.primary_category, abstract=abstract, abs_url=p.abs_url)


def build_server(client: ArxivClient | None = None, cache_dir: Path | None = None) -> MCPServer:

    @asynccontextmanager
    async def lifespan(_server: MCPServer) -> AsyncIterator[ArxivClient]:
        c = client or ArxivClient(cache_dir or Path(os.environ.get("RESEARCH_MCP_CACHE", default_cache_dir())))
        try:
            yield c
        finally:
            if client is None:
                await c.aclose()

    mcp = MCPServer(
        "research",
        title="arXiv reader",
        version="0.1.0",
        instructions=(
            "Search and read arXiv papers. search_papers to find candidates, get_paper for the full "
            "abstract and metadata, read_paper with no section to see the outline, then read_paper with "
            "a section name (e.g. 'Method', 'Results', 'Limitations') to read it. Quote and cite by arXiv "
            "id and section. Requests are rate-limited to one every 3 seconds, so batch your plan."
        ),
        lifespan=lifespan,
    )

    def arx(ctx: Context) -> ArxivClient:
        return ctx.request_context.lifespan_context

    @mcp.tool(annotations=READ_ONLY_WEB)
    async def search_papers(
        query: Annotated[str, Field(description="Free text, or arXiv field syntax: ti:, au:, abs:, cat:, e.g. 'au:Malkov AND ti:HNSW'")],
        ctx: Context,
        max_results: Annotated[int, Field(ge=1, le=50)] = 10,
        sort: Annotated[Literal["relevance", "newest", "updated"], Field(description="Ranking")] = "relevance",
        category: Annotated[str | None, Field(description="Restrict to a category, e.g. cs.LG or cs.CL")] = None,
        start: Annotated[int, Field(ge=0, le=10000, description="Offset for paging")] = 0,
    ) -> SearchResults:
        """Search arXiv and return matching papers with a short abstract preview."""
        try:
            total, papers = await arx(ctx).search(query, max_results, start, sort, category)
        except ArxivError as e:
            raise ToolError(str(e)) from e
        return SearchResults(total_results=total, returned=len(papers), papers=[_summary(p) for p in papers])

    @mcp.tool(annotations=READ_ONLY_WEB)
    async def get_paper(arxiv_id: Annotated[str, Field(description="arXiv id or URL, e.g. 1603.09320 or https://arxiv.org/abs/1603.09320")],
                        ctx: Context) -> PaperDetail:
        """Full metadata and abstract for one paper."""
        try:
            p = await arx(ctx).paper(arxiv_id)
        except ArxivError as e:
            raise ToolError(str(e)) from e
        return PaperDetail(arxiv_id=p.arxiv_id, title=p.title, authors=p.authors, abstract=p.summary,
                           published=p.published, updated=p.updated, categories=p.categories,
                           primary_category=p.primary_category, abs_url=p.abs_url, pdf_url=p.pdf_url,
                           doi=p.doi, journal_ref=p.journal_ref, comment=p.comment)

    @mcp.tool(annotations=READ_ONLY_WEB)
    async def get_bibtex(arxiv_id: Annotated[str, Field(description="arXiv id or URL")], ctx: Context) -> str:
        """A BibTeX @misc entry for the paper (with DOI and journal reference when arXiv has them)."""
        try:
            return bibtex(await arx(ctx).paper(arxiv_id))
        except ArxivError as e:
            raise ToolError(str(e)) from e

    @mcp.tool(annotations=READ_ONLY_WEB)
    async def read_paper(
        arxiv_id: Annotated[str, Field(description="arXiv id or URL")],
        ctx: Context,
        section: Annotated[str | None, Field(description="Section title or prefix, e.g. 'Introduction', '3', 'Results'. Omit for the outline.")] = None,
        offset: Annotated[int, Field(ge=0, description="Character offset within the section, for long sections")] = 0,
        max_chars: Annotated[int, Field(ge=500, le=30000)] = 12000,
    ) -> PaperText:
        """Read a paper's PDF as text. Without a section: the outline (section titles and
        sizes) plus the abstract. With a section: that section's text, paged by max_chars."""
        try:
            aid = normalize_id(arxiv_id)
            doc = await arx(ctx).document(aid)
        except ArxivError as e:
            raise ToolError(str(e)) from e
        outline = [OutlineEntry(**o) for o in doc.outline()]
        if section is None:
            first = doc.find("abstract") or (doc.sections[0] if doc.sections else None)
            text = first.text[:max_chars] if first else ""
            return PaperText(arxiv_id=aid, pages=doc.pages, outline=outline, section=None, text=text,
                             offset=0, next_offset=None)
        s = doc.find(section)
        if s is None:
            raise ToolError(f"no section matching {section!r}; sections: {', '.join(o.title for o in outline)}")
        chunk = s.text[offset: offset + max_chars]
        nxt = offset + max_chars if offset + max_chars < len(s.text) else None
        return PaperText(arxiv_id=aid, pages=doc.pages, outline=outline, section=s.title, text=chunk,
                         offset=offset, next_offset=nxt)

    @mcp.prompt()
    def triage_paper(arxiv_id: str) -> str:
        """Read a paper and produce a structured triage."""
        return (
            f"Triage arXiv paper {arxiv_id}. Use get_paper, then read_paper for the outline, then read the "
            "method, results and limitations sections. Report: the claim in one sentence; the method; the "
            "evidence (datasets, baselines, headline numbers with the table or section they come from); "
            "weaknesses and threats to validity; and whether it is worth a full read for my work. "
            "Cite every number by section."
        )

    return mcp


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="research-mcp", description=__doc__.splitlines()[0])
    ap.add_argument("--cache", type=Path, help="PDF cache dir (default ~/.cache/research-mcp)")
    ap.add_argument("--http", action="store_true", help="serve streamable HTTP instead of stdio")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8766)
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, stream=sys.stderr, format="%(name)s: %(message)s")
    server = build_server(cache_dir=args.cache)
    if args.http:
        server.run(transport="streamable-http", host=args.host, port=args.port)
    else:
        server.run()


if __name__ == "__main__":
    main()
