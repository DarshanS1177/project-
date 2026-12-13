"""Database engine, session factory, and pgvector / SQLite fallback detection."""

from __future__ import annotations

import logging
from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.db.models import Base

logger = logging.getLogger(__name__)

_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None
_db_backend: str = "uninitialized"
_pgvector_available: bool = False


def _try_enable_pgvector(engine: Engine) -> bool:
    """Check if pgvector extension exists or can be enabled in PostgreSQL."""
    if not engine.url.drivername.startswith("postgresql"):
        return False
    try:
        with engine.connect() as conn:
            ext_installed = conn.execute(
                text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
            ).scalar()
            if ext_installed:
                return True
            ext_available = conn.execute(
                text("SELECT 1 FROM pg_available_extensions WHERE name = 'vector'")
            ).scalar()
            if ext_available:
                conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
                conn.commit()
                return True
    except Exception as exc:
        logger.info("pgvector not available; using SQL/TF-IDF fallback: %s", exc)
    return False


def init_engine(database_url: str | None = None, allow_sqlite_fallback: bool = True) -> Engine:
    """Initialize SQLAlchemy engine, falling back to local SQLite if PostgreSQL is unreachable."""
    global _engine, _SessionLocal, _db_backend, _pgvector_available

    settings = get_settings()
    target_url = database_url or settings.database_url

    if target_url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
        engine = create_engine(target_url, connect_args=connect_args, future=True)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        _engine = engine
        _SessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False)
        _db_backend = "sqlite"
        _pgvector_available = False
        Base.metadata.create_all(bind=_engine)
        return _engine

    try:
        engine = create_engine(
            target_url,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
            connect_args={"connect_timeout": 3},
            future=True,
        )
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        _engine = engine
        _SessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False)
        _db_backend = "postgresql"
        _pgvector_available = _try_enable_pgvector(_engine)
        Base.metadata.create_all(bind=_engine)
        return _engine
    except Exception as exc:
        if not allow_sqlite_fallback:
            raise
        logger.warning(
            "PostgreSQL unreachable (%s); falling back to local SQLite database.", exc
        )
        fallback_path = Path("weathergpt_local.db").resolve()
        fallback_url = f"sqlite:///{fallback_path.as_posix()}"
        engine = create_engine(
            fallback_url, connect_args={"check_same_thread": False}, future=True
        )
        _engine = engine
        _SessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False)
        _db_backend = "sqlite_fallback"
        _pgvector_available = False
        Base.metadata.create_all(bind=_engine)
        return _engine


def get_engine() -> Engine:
    """Return initialized SQLAlchemy engine."""
    if _engine is None:
        return init_engine()
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    """Return initialized sessionmaker."""
    if _SessionLocal is None:
        init_engine()
    assert _SessionLocal is not None
    return _SessionLocal


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session."""
    factory = get_session_factory()
    db = factory()
    try:
        yield db
    finally:
        db.close()


def get_db_status() -> dict[str, object]:
    """Return current DB backend and pgvector availability."""
    if _engine is None:
        init_engine()
    return {
        "backend": _db_backend,
        "pgvector_enabled": _pgvector_available,
    }


def reset_engine() -> None:
    """Reset global engine (used by tests)."""
    global _engine, _SessionLocal, _db_backend, _pgvector_available
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _SessionLocal = None
    _db_backend = "uninitialized"
    _pgvector_available = False
