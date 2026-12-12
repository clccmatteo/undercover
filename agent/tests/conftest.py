from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from agent import tools
from backend.main import app


@pytest.fixture(autouse=True)
def backend(tmp_path, monkeypatch) -> Iterator[TestClient]:
    """The real backend in process, on its own database, in place of the network."""
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(tools, "backend", lambda: TestClient(app))
    with TestClient(app) as client:
        yield client
