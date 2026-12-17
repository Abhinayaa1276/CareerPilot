"""SQLAlchemy engine, session lifecycle, and base model mixins."""
from __future__ import annotations

from collections.abc import Generator
from datetime import datetime
from typing import Any
from urllib.parse import parse_qsl, urlsplit

from sqlalchemy import DateTime, create_engine, event, func, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app.core.config import LOCAL_DB_HOSTS, settings


def build_engine(database_url: str | None = None) -> Engine:
    """Create a SQLAlchemy engine tuned for Supabase Session Pooler or test SQLite."""
    url = database_url or settings.normalized_database_url

    if url.startswith("sqlite"):
        connect_args = {"check_same_thread": False, "timeout": 15}
        sqlite_engine = create_engine(url, connect_args=connect_args, pool_pre_ping=True)

        @event.listens_for(sqlite_engine, "connect")
        def _configure_sqlite_connection(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            try:
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.execute("PRAGMA journal_mode=WAL")
                cursor.execute("PRAGMA synchronous=NORMAL")
                cursor.execute("PRAGMA temp_store=MEMORY")
                cursor.execute("PRAGMA cache_size=-32000")
                cursor.execute("PRAGMA busy_timeout=5000")
            finally:
                cursor.close()

        return sqlite_engine

    parts = urlsplit(url)
    query_params = {k.lower(): v for k, v in parse_qsl(parts.query, keep_blank_values=True)}
    host = (parts.hostname or "").lower()
    connect_args: dict[str, Any] = {}
    if host and host not in LOCAL_DB_HOSTS and "sslmode" not in query_params and settings.DB_SSL_MODE:
        connect_args["sslmode"] = settings.DB_SSL_MODE

    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
        pool_timeout=settings.DB_POOL_TIMEOUT,
        pool_recycle=settings.DB_POOL_RECYCLE,
        connect_args=connect_args,
    )


engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """Base declarative class for all CareerPilot ORM models."""


class TimestampMixin:
    """Standard UTC created_at and updated_at audit timestamps."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


def get_db() -> Generator[Session, None, None]:
    """Yield a scoped database session and ensure rollback/cleanup on error."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def check_database_health() -> tuple[bool, str | None]:
    """Verify database connectivity using a lightweight read-only query."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, None
    except Exception as exc:
        return False, exc.__class__.__name__
