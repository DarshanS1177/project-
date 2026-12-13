"""Pytest fixtures for isolated fast API & service testing."""

from __future__ import annotations

from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.db.seed import seed_database
from app.db.session import get_session_factory, init_engine, reset_engine
from app.main import create_app
from app.services.cache import (
    api_rate_limiter,
    forecast_cache,
    geocode_cache,
    upstream_rate_limiter,
)


@pytest.fixture(autouse=True)
def reset_state(tmp_path: Path):
    """Ensure every test starts with a clean SQLite DB and cleared caches/rate-limiters."""
    reset_engine()
    forecast_cache.clear()
    geocode_cache.clear()
    api_rate_limiter.reset()
    upstream_rate_limiter.reset()

    db_file = tmp_path / "test_weathergpt.db"
    init_engine(database_url=f"sqlite:///{db_file.as_posix()}", allow_sqlite_fallback=False)
    factory = get_session_factory()
    with factory() as db:
        seed_database(db)
    yield
    reset_engine()


@pytest.fixture()
def db_session():
    factory = get_session_factory()
    with factory() as db:
        yield db


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch):
    """FastAPI TestClient using the already-initialized test database."""
    monkeypatch.setattr("app.main.init_engine", lambda *args, **kwargs: None)
    app = create_app()
    with TestClient(app) as c:
        yield c
