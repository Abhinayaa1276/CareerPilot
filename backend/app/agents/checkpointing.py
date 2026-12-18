"""Persistent LangGraph SQLite checkpointer utilities with thread isolation."""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Iterator

from langgraph.checkpoint.sqlite import SqliteSaver

from app.core.config import settings


def make_isolated_thread_id(user_id: int, execution_id: str) -> str:
    """Construct a user-scoped LangGraph thread_id preventing cross-student state access."""
    return f"u:{int(user_id)}:{execution_id.strip()}"


def assert_thread_belongs_to_user(thread_id: str, user_id: int) -> None:
    """Verify a LangGraph thread_id belongs strictly to the authenticated user."""
    expected_prefix = f"u:{int(user_id)}:"
    if not (thread_id or "").startswith(expected_prefix):
        raise PermissionError("Checkpoint thread does not belong to authenticated user.")


@contextmanager
def open_sqlite_checkpointer(db_path: str | None = None) -> Iterator[SqliteSaver]:
    """Yield a configured SqliteSaver backed by a persistent SQLite checkpoint database."""
    resolved_path = Path(db_path or settings.effective_checkpoint_db_path)
    resolved_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(resolved_path), check_same_thread=False, timeout=15.0)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        saver = SqliteSaver(conn)
        saver.setup()
        yield saver
    finally:
        conn.close()
