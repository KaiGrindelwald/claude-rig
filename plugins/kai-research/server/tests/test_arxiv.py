import time

import httpx
import pytest

from research_mcp.arxiv import ArxivClient, ArxivError, bibtex, normalize_id, parse_feed, split_sections

from conftest import FIX


@pytest.mark.parametrize("raw,expected", [
    ("1603.09320", "1603.09320"), ("1603.09320v4", "1603.09320v4"), ("arXiv:2401.12345", "2401.12345"),
    ("https://arxiv.org/abs/1603.09320v2", "1603.09320v2"), ("https://arxiv.org/pdf/2401.12345.pdf", "2401.12345"),
    ("hep-th/9901001", "hep-th/9901001"), ("math.GT/0309136v1", "math.GT/0309136v1"),
])
def test_normalize_id(raw, expected):
    assert normalize_id(raw) == expected


@pytest.mark.parametrize("bad", ["../../etc/passwd", "1603.09320/../x", "2401.123", "http://evil.com/abs/1", "", "1603.09320&max_results=999"])
def test_normalize_id_rejects(bad):
    with pytest.raises(ArxivError):
        normalize_id(bad)


def test_parse_feed():
    total, papers = parse_feed((FIX / "search.xml").read_text())
    p = papers[0]
    assert total == 137 and len(papers) == 2
    assert p.arxiv_id == "1603.09320v4" and p.title.startswith("Efficient and robust") and "\n" not in p.title
    assert p.authors == ["Yu. A. Malkov", "D. A. Yashunin"] and p.primary_category == "cs.DS"
    assert p.doi == "10.1109/TPAMI.2018.2889473" and p.year == "2016"
    assert papers[1].arxiv_id == "hep-th/9901001v2"


def test_api_error_entry_raises():
    with pytest.raises(ArxivError, match="incorrect id format"):
        parse_feed((FIX / "error.xml").read_text())


def test_bibtex():
    _, papers = parse_feed((FIX / "search.xml").read_text())
    b = bibtex(papers[0])
    assert b.startswith("@misc{malkov2016efficient,")
    assert "eprint = {1603.09320}" in b and "doi = {10.1109/TPAMI.2018.2889473}" in b
    assert "author = {Yu. A. Malkov and D. A. Yashunin}" in b
    assert bibtex(papers[1]).count("{") == bibtex(papers[1]).count("}")


def test_split_sections_headings():
    text = "Title line\nAbstract\nabs text\n1 Introduction\nintro.\nWe use 3 GPUs.\n2. Related Work\nrw\n3.1 Details\nd\nREFERENCES\n[1] x"
    titles = [s.title for s in split_sections(text)]
    assert titles == ["Front matter", "Abstract", "1 Introduction", "2. Related Work", "3.1 Details", "References"]


@pytest.mark.anyio
async def test_search_builds_query(client, fake):
    total, papers = await client.search("hnsw graph", max_results=5, sort_by="newest", category="cs.DS")
    q = fake.requests[-1].url.params
    assert q["search_query"] == "(all:hnsw AND all:graph) AND cat:cs.DS"
    assert q["sortBy"] == "submittedDate" and q["max_results"] == "5" and total == 137
    await client.search("au:Malkov AND ti:HNSW")
    assert fake.requests[-1].url.params["search_query"] == "au:Malkov AND ti:HNSW"
    with pytest.raises(ArxivError):
        await client.search("x", category="cs.DS) OR all:(y")


@pytest.mark.anyio
async def test_document_follows_redirect_caches_and_sections(client, fake, tmp_path):
    doc = await client.document("1603.09320")
    titles = [s["title"] for s in doc.outline()]
    assert titles[:3] == ["Front matter", "Abstract", "1 Introduction"]
    assert "3.1 Layer Assignment" in titles and "References" in titles
    assert doc.find("results").text.startswith("HNSW reaches 0.99")
    assert doc.find("3").title == "3 Method"
    n = len(fake.requests)
    client._docs.clear()
    await client.document("1603.09320")            # served from the disk cache
    assert len(fake.requests) == n and (tmp_path / "cache" / "1603.09320.pdf").exists()


@pytest.mark.anyio
async def test_refuses_offsite_redirect_and_non_pdf(client):
    with pytest.raises(ArxivError, match="refusing"):
        await client.document("2401.00001")
    with pytest.raises(ArxivError, match="did not return a PDF"):
        await client.document("2401.00002")


@pytest.mark.anyio
async def test_rate_limit_spaces_requests(fake, tmp_path):
    c = ArxivClient(tmp_path, min_interval_s=0.3, transport=httpx.MockTransport(fake))
    t0 = time.monotonic()
    for _ in range(3):
        await c.paper("1603.09320")
    assert time.monotonic() - t0 >= 0.6
