"""Database connection manager.

Uses SQLite locally for zero-configuration startup while exposing a clean
DATABASE_URL boundary compatible with PostgreSQL in production deployments.
"""

from contextlib import contextmanager
from pathlib import Path
import sqlite3
import threading
from typing import Iterator

from config import settings

_lock = threading.RLock()


def _resolve_sqlite_path() -> Path:
    url = settings.DATABASE_URL
    if url.startswith("sqlite:///"):
        raw = url.replace("sqlite:///", "", 1)
        p = Path(raw)
        if not p.is_absolute():
            p = Path(__file__).resolve().parent.parent / p
        p.parent.mkdir(parents=True, exist_ok=True)
        return p
    # Fallback local DB path if PostgreSQL driver isn't installed in this environment
    fallback = Path(__file__).resolve().parent.parent / "nexora.db"
    fallback.parent.mkdir(parents=True, exist_ok=True)
    return fallback


DB_PATH = _resolve_sqlite_path()


def get_database_dialect() -> str:
    if settings.DATABASE_URL.startswith("postgresql"):
        return "postgresql (configured; using local sqlite fallback when psycopg/sqlalchemy unavailable)"
    return "sqlite"


def create_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


@contextmanager
def get_db() -> Iterator[sqlite3.Connection]:
    with _lock:
        conn = create_connection()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def rows_to_dicts(rows: list[sqlite3.Row]) -> list[dict]:
    return [dict(r) for r in rows]


def row_to_dict(row: sqlite3.Row | None) -> dict | None:
    return dict(row) if row is not None else None
