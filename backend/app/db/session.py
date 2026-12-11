"""Database engine and session management.

The DATABASE_URL environment variable selects the backend. The default is
SQLite for local development; the same models run on PostgreSQL unchanged
(Set DATABASE_URL to a postgresql:// URL when migrating). SQLite sessions
disable check_same_thread because FastAPI serves each request on a pooled
thread.
"""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

_engine: Engine | None = None


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        database_url = get_settings().database_url or "sqlite:///./driver_safety.db"
        connect_args = (
            # SQLite needs this for FastAPI's threadpool; other drivers reject the flag.
            {"check_same_thread": False}
            if database_url.startswith("sqlite")
            else {}
        )
        _engine = create_engine(database_url, connect_args=connect_args, future=True)
    return _engine


def reset_engine() -> None:
    """Test helper: forces the next get_engine() call to rebuild (used to
    point the app at an isolated in-memory database)."""
    global _engine
    _engine = None


def make_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), autoflush=False, expire_on_commit=False, future=True)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency: one session per request, always closed."""
    db = make_session_factory()()
    try:
        yield db
    finally:
        db.close()
