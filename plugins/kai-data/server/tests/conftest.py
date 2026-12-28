import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@pytest.fixture(scope="session")
def db_path(tmp_path_factory) -> Path:
    from warehouse_agent.data.generate import generate
    p = tmp_path_factory.mktemp("wh") / "warehouse.duckdb"
    generate(p, n_orders=3000)          # small but complete: every table populated
    return p


@pytest.fixture()
def warehouse(db_path, tmp_path):
    from warehouse_mcp.server import Warehouse
    return Warehouse.open(db_path, tmp_path / "audit.jsonl")


@pytest.fixture()
def anyio_backend():
    return "asyncio"
