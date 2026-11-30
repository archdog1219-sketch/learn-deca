from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
import sqlite3

from learndeca.services.path_service import get_path_service


def sat_db_path() -> Path:
    return get_path_service().get_user_root() / "sat.db"


@contextmanager
def connect(db_path: Path) -> Iterator[sqlite3.Connection]:
    """Open, commit on success, and always close."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()
