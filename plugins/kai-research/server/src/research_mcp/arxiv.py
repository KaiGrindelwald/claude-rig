"""Small arXiv client: Atom API search and metadata, PDF download with a cache,
and text extraction split into sections.

Courtesy and safety:
- arXiv asks API users to wait about 3 s between requests; a shared async lock
  spaces calls (configurable for tests).
- arXiv ids are validated against the two official formats before they touch a
  URL or a cache filename, so an id can't redirect a request or escape the cache.
- PDFs are streamed with a size cap and only from arxiv.org hosts.
"""
from __future__ import annotations

import asyncio
import io
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

import httpx
from pypdf import PdfReader

API_URL = "https://export.arxiv.org/api/query"
PDF_URL = "https://arxiv.org/pdf/{id}"
ALLOWED_HOSTS = {"arxiv.org", "export.arxiv.org", "www.arxiv.org"}
USER_AGENT = "research-mcp/0.1 (+https://github.com/KaiGrindelwald/claude-rig)"
MAX_PDF_BYTES = 40 * 1024 * 1024

NS = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom",
      "os": "http://a9.com/-/spec/opensearch/1.1/"}

# 2401.12345, 2401.12345v3, 0704.0001 (4-digit after 2007-2014), and old style hep-th/9901001v2
_NEW_ID = re.compile(r"^(\d{4}\.\d{4,5})(v\d+)?$")
_OLD_ID = re.compile(r"^([a-z\-]+(\.[A-Z]{2})?/\d{7})(v\d+)?$")
_URL_ID = re.compile(r"arxiv\.org/(?:abs|pdf)/([^?#\s]+?)(?:\.pdf)?(?:[?#].*)?$")


class ArxivError(RuntimeError):
    pass


def normalize_id(raw: str) -> str:
    """Accept an id, an abs/pdf URL or 'arXiv:' prefix; return the bare id (version kept)."""
    s = raw.strip()
    m = _URL_ID.search(s)
    if m:
        s = m.group(1)
    s = re.sub(r"^arxiv:", "", s, flags=re.I)
    if _NEW_ID.match(s) or _OLD_ID.match(s):
        return s
    raise ArxivError(f"not an arXiv id: {raw!r} (expected e.g. 2401.12345 or hep-th/9901001)")


@dataclass
class Paper:
    arxiv_id: str
    title: str
    authors: list[str]
    summary: str
    published: str
    updated: str
    categories: list[str]
    primary_category: str
    abs_url: str
    pdf_url: str
    doi: str | None = None
    journal_ref: str | None = None
    comment: str | None = None

    @property
    def year(self) -> str:
        return self.published[:4]


def _clean(s: str | None) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def parse_feed(xml_text: str) -> tuple[int, list[Paper]]:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        raise ArxivError(f"arXiv returned malformed XML: {e}") from e
    total = int(root.findtext("os:totalResults", "0", NS) or 0)
    papers = []
    for e in root.findall("a:entry", NS):
        abs_url = _clean(e.findtext("a:id", "", NS))
        if "/api/errors" in abs_url:            # arXiv reports query errors as a fake entry
            raise ArxivError(_clean(e.findtext("a:summary", "", NS)) or "arXiv API error")
        aid = abs_url.rsplit("/abs/", 1)[-1]
        pdf = next((l.get("href") for l in e.findall("a:link", NS) if l.get("title") == "pdf"),
                   PDF_URL.format(id=aid))
        prim = e.find("arxiv:primary_category", NS)
        papers.append(Paper(
            arxiv_id=aid,
            title=_clean(e.findtext("a:title", "", NS)),
            authors=[_clean(a.findtext("a:name", "", NS)) for a in e.findall("a:author", NS)],
            summary=_clean(e.findtext("a:summary", "", NS)),
            published=_clean(e.findtext("a:published", "", NS)),
            updated=_clean(e.findtext("a:updated", "", NS)),
            categories=[c.get("term") for c in e.findall("a:category", NS) if c.get("term")],
            primary_category=prim.get("term") if prim is not None else "",
            abs_url=abs_url,
            pdf_url=pdf,
            doi=_clean(e.findtext("arxiv:doi", None, NS)) or None,
            journal_ref=_clean(e.findtext("arxiv:journal_ref", None, NS)) or None,
            comment=_clean(e.findtext("arxiv:comment", None, NS)) or None,
        ))
    return total, papers


def bibtex(p: Paper) -> str:
    first = re.sub(r"[^A-Za-z]", "", (p.authors[0].split()[-1] if p.authors else "anon")).lower() or "anon"
    word = next((w.lower() for w in re.findall(r"[A-Za-z]+", p.title) if len(w) > 3), "paper")
    base_id = re.sub(r"v\d+$", "", p.arxiv_id)
    esc = lambda s: s.replace("{", "\\{").replace("}", "\\}")
    fields = [
        ("title", "{" + esc(p.title) + "}"),
        ("author", " and ".join(esc(a) for a in p.authors)),
        ("year", p.year),
        ("eprint", base_id),
        ("archivePrefix", "arXiv"),
        ("primaryClass", p.primary_category),
        ("url", f"https://arxiv.org/abs/{base_id}"),
    ]
    if p.doi:
        fields.append(("doi", p.doi))
    if p.journal_ref:
        fields.append(("note", esc(p.journal_ref)))
    body = ",\n".join(f"  {k} = {{{v}}}" for k, v in fields if v)
    return f"@misc{{{first}{p.year}{word},\n{body}\n}}"


# --------------------------------------------------------------------------- sections

_KNOWN = ("abstract", "introduction", "background", "related work", "preliminaries", "method", "methods",
          "methodology", "approach", "model", "experiments", "experimental setup", "evaluation", "results",
          "analysis", "discussion", "limitations", "conclusion", "conclusions", "future work",
          "acknowledgements", "acknowledgments", "references", "appendix", "ethics statement")
_NUMBERED = re.compile(r"^(?:\d{1,2}|[IVX]{1,4}|[A-H])(?:\.\d{1,2})?\.?\s+([A-Z][^\n]{1,70})$")


@dataclass
class Section:
    title: str
    text: str
    level: int = 1


@dataclass
class Document:
    pages: int
    sections: list[Section] = field(default_factory=list)

    def outline(self) -> list[dict]:
        return [{"title": s.title, "chars": len(s.text)} for s in self.sections]

    def find(self, name: str) -> Section | None:
        key = name.strip().lower()
        for s in self.sections:                       # exact, then prefix, then substring
            if s.title.lower() == key:
                return s
        for s in self.sections:
            t = re.sub(r"^[\dIVXA-H.]+\s+", "", s.title.lower())
            if t == key or t.startswith(key):
                return s
        return next((s for s in self.sections if key in s.title.lower()), None)


def _heading(line: str) -> tuple[str, int] | None:
    s = line.strip()
    if not 3 <= len(s) <= 80 or s.endswith((".", ",", ";", ":")):
        return None
    low = re.sub(r"[^a-z ]", "", s.lower()).strip()
    if low in _KNOWN:
        return s.title() if s.isupper() else s, 1
    m = _NUMBERED.match(s)
    if m and len(m.group(1).split()) <= 8 and not re.search(r"\d{3,}|[=<>%]", m.group(1)):
        level = 2 if re.match(r"^\d{1,2}\.\d", s) else 1
        return s, level
    return None


def split_sections(text: str) -> list[Section]:
    sections: list[Section] = [Section("Front matter", "")]
    for line in text.splitlines():
        h = _heading(line)
        if h:
            sections.append(Section(h[0], "", h[1]))
        else:
            sections[-1].text += line + "\n"
    for s in sections:
        s.text = re.sub(r"[ \t]+\n", "\n", s.text).strip()
    return [s for s in sections if s.text or s.title != "Front matter"]


def extract(pdf_bytes: bytes) -> Document:
    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
        text = "\n".join((p.extract_text() or "") for p in reader.pages)
    except Exception as e:  # pypdf raises many types on damaged files
        raise ArxivError(f"could not read PDF: {e}") from e
    text = re.sub(r"-\n(?=[a-z])", "", text)           # re-join hyphenated line breaks
    return Document(pages=len(reader.pages), sections=split_sections(text))


# --------------------------------------------------------------------------- client

class ArxivClient:
    def __init__(self, cache_dir: Path, min_interval_s: float = 3.0,
                 transport: httpx.AsyncBaseTransport | None = None, timeout_s: float = 30.0) -> None:
        self.cache_dir = cache_dir
        self.min_interval_s = min_interval_s
        self._lock = asyncio.Lock()
        self._last = 0.0
        self._http = httpx.AsyncClient(transport=transport, timeout=timeout_s, follow_redirects=False,
                                       headers={"User-Agent": USER_AGENT})
        self._docs: dict[str, Document] = {}

    async def aclose(self) -> None:
        await self._http.aclose()

    async def _get(self, url: str, params: dict | None = None, stream_cap: int | None = None) -> httpx.Response | bytes:
        for _ in range(4):                               # follow at most 3 redirects, arxiv hosts only
            host = httpx.URL(url).host
            if host not in ALLOWED_HOSTS:
                raise ArxivError(f"refusing to fetch from {host}")
            async with self._lock:
                wait = self.min_interval_s - (time.monotonic() - self._last)
                if wait > 0:
                    await asyncio.sleep(wait)
                self._last = time.monotonic()
                if stream_cap is None:
                    r = await self._http.get(url, params=params)
                    if r.is_redirect:
                        url, params = str(r.next_request.url), None
                        continue
                    if r.status_code != 200:
                        raise ArxivError(f"arXiv returned HTTP {r.status_code} for {url}")
                    return r
                async with self._http.stream("GET", url) as r:
                    if r.is_redirect:
                        url = str(r.next_request.url)
                        continue
                    if r.status_code != 200:
                        raise ArxivError(f"arXiv returned HTTP {r.status_code} for {url}")
                    buf = bytearray()
                    async for chunk in r.aiter_bytes():
                        buf += chunk
                        if len(buf) > stream_cap:
                            raise ArxivError(f"PDF larger than {stream_cap // 2**20} MB")
                    return bytes(buf)
        raise ArxivError("too many redirects")

    async def search(self, query: str, max_results: int = 10, start: int = 0,
                     sort_by: str = "relevance", category: str | None = None) -> tuple[int, list[Paper]]:
        q = query.strip()
        if not q:
            raise ArxivError("empty query")
        # free text becomes all:term AND all:term; field syntax (ti:, au:, abs:, cat:) passes through
        if not re.search(r"\b(ti|au|abs|co|jr|cat|rn|all|id):", q):
            terms = re.findall(r'"[^"]+"|\S+', q)
            q = " AND ".join(f"all:{t}" for t in terms)
        if category:
            if not re.fullmatch(r"[a-z\-]+(\.[A-Za-z\-]+)?", category):
                raise ArxivError(f"bad category {category!r}")
            q = f"({q}) AND cat:{category}"
        sort = {"relevance": "relevance", "newest": "submittedDate", "updated": "lastUpdatedDate"}[sort_by]
        r = await self._get(API_URL, params={"search_query": q, "start": start, "max_results": max_results,
                                             "sortBy": sort, "sortOrder": "descending"})
        return parse_feed(r.text)

    async def paper(self, arxiv_id: str) -> Paper:
        aid = normalize_id(arxiv_id)
        r = await self._get(API_URL, params={"id_list": aid, "max_results": 1})
        _, papers = parse_feed(r.text)
        if not papers or not papers[0].title:
            raise ArxivError(f"no arXiv paper {aid}")
        return papers[0]

    async def document(self, arxiv_id: str) -> Document:
        aid = normalize_id(arxiv_id)
        if aid in self._docs:
            return self._docs[aid]
        path = self.cache_dir / (aid.replace("/", "_") + ".pdf")
        if path.exists():
            data = path.read_bytes()
        else:
            data = await self._get(PDF_URL.format(id=aid), stream_cap=MAX_PDF_BYTES)
            if not data.startswith(b"%PDF"):
                raise ArxivError(f"arXiv did not return a PDF for {aid}")
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        doc = extract(data)
        self._docs[aid] = doc
        return doc
