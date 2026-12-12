import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend import seed
from backend.main import app

SEED_FILES = [
    "claims.json",
    "policies.json",
    "customers.json",
    "plans.json",
    "handlers.json",
    "company.json",
    "policy_wording.md",
]


@pytest.fixture(autouse=True)
def database(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as client:
        yield client


@pytest.fixture
def data_folder(tmp_path) -> Path:
    """A folder that holds only the files the backend is seeded from."""
    folder = tmp_path / "data"
    folder.mkdir()
    for name in SEED_FILES:
        shutil.copy(seed.DATA / name, folder)
    return folder
