"""A running tally of model usage so the student can watch their Pro plan."""

from __future__ import annotations

import time
from pathlib import Path

from deeptutor.sat.db import connect


class UsageLog:
    def __init__(self, db_path: Path):
        self._path = db_path
        with connect(db_path) as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS usage_log (task TEXT, model TEXT, input_tokens INTEGER,"
                " output_tokens INTEGER, at REAL)"
            )

    def add(self, task: str, model: str, in_tok: int, out_tok: int) -> None:
        with connect(self._path) as conn:
            conn.execute("INSERT INTO usage_log VALUES (?,?,?,?,?)", (task, model, in_tok, out_tok, time.time()))

    def totals(self) -> dict[str, dict[str, int]]:
        with connect(self._path) as conn:
            rows = conn.execute(
                "SELECT model, COUNT(*), SUM(input_tokens), SUM(output_tokens) FROM usage_log GROUP BY model"
            ).fetchall()
        return {r[0]: {"calls": r[1], "input": r[2] or 0, "output": r[3] or 0} for r in rows}
