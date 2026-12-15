"""Shared pytest fixtures using an isolated temporary SQLite database."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Force isolated test environment BEFORE importing application modules.
_TEST_DB_FILE = Path(tempfile.gettempdir()) / "careerpilot_test.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB_FILE.as_posix()}"
os.environ["SECRET_KEY"] = "careerpilot-isolated-test-secret-key-12345"
os.environ["APP_ENV"] = "test"
os.environ["CORS_ORIGINS"] = "http://localhost:5173,http://localhost:3000"

from app.core.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="function", autouse=True)
def reset_test_database():
    """Recreate schema cleanly for each test function in isolated SQLite."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client
