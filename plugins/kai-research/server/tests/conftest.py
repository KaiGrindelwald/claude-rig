import io
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
FIX = Path(__file__).parent / "fixtures"


def make_pdf() -> bytes:
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    y = 740
    def line(t):
        nonlocal y
        if y < 60:
            c.showPage(); y = 740
        c.drawString(72, y, t); y -= 16
    line("Efficient and robust approximate nearest neighbor search")
    line("Abstract")
    line("We present a new approach for approximate nearest neighbor search.")
    line("1 Introduction")
    for i in range(40):
        line(f"Introduction sentence number {i} about proximity graphs and recall.")
    line("2 Related Work")
    line("Prior work includes NSW graphs and product quantization.")
    line("3 Method")
    line("3.1 Layer Assignment")
    line("Each element gets a random level drawn from an exponential distribution.")
    line("4 Results")
    line("HNSW reaches 0.99 recall at 10x fewer distance computations.")
    line("References")
    line("[1] Malkov et al. 2014.")
    c.save()
    return buf.getvalue()


class FakeArxiv:
    """httpx transport that plays arXiv: Atom API, PDF endpoint, one redirect, logging every request."""

    def __init__(self):
        self.requests: list[httpx.Request] = []
        self.pdf = make_pdf()

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        url = request.url
        if url.host == "export.arxiv.org" and url.path == "/api/query":
            ids = url.params.get("id_list")
            if ids == "9999.99999":
                return httpx.Response(200, text=(FIX / "error.xml").read_text())
            return httpx.Response(200, text=(FIX / "search.xml").read_text())
        if url.host == "arxiv.org" and url.path == "/pdf/1603.09320":
            return httpx.Response(301, headers={"Location": "https://arxiv.org/pdf/1603.09320v4"})
        if url.host == "arxiv.org" and url.path == "/pdf/1603.09320v4":
            return httpx.Response(200, content=self.pdf, headers={"Content-Type": "application/pdf"})
        if url.host == "arxiv.org" and url.path == "/pdf/2401.00001":
            return httpx.Response(301, headers={"Location": "https://evil.example.com/x.pdf"})
        if url.host == "arxiv.org" and url.path == "/pdf/2401.00002":
            return httpx.Response(200, content=b"<html>not a pdf</html>")
        return httpx.Response(404)


@pytest.fixture()
def fake():
    return FakeArxiv()


@pytest.fixture()
def client(fake, tmp_path):
    from research_mcp.arxiv import ArxivClient
    return ArxivClient(tmp_path / "cache", min_interval_s=0, transport=httpx.MockTransport(fake))


@pytest.fixture()
def anyio_backend():
    return "asyncio"
