"""The timed mock exam: how many questions to draw per area, and a stored history of results."""

from __future__ import annotations

import json
from pathlib import Path
import time

from learndeca.sat.db import connect


def allocate(counts: dict[str, int], n: int) -> dict[str, int]:
    """Split ``n`` questions across areas in proportion to what the bank holds (largest remainder).

    The bank built from DECA's sample exams mirrors the real blueprint, so this keeps the mock's mix realistic.
    Never asks an area for more than it has; a bank smaller than ``n`` is used whole.
    """
    total = sum(counts.values())
    if total == 0:
        return {}
    n = min(n, total)
    quotas = {k: n * v / total for k, v in counts.items()}
    out = {k: int(q) for k, q in quotas.items()}
    leftover = n - sum(out.values())
    for k in sorted(counts, key=lambda k: quotas[k] - out[k], reverse=True):
        if leftover <= 0:
            break
        if out[k] < counts[k]:
            out[k] += 1
            leftover -= 1
    return {k: v for k, v in out.items() if v > 0}


class MockStore:
    def __init__(self, db_path: Path):
        self._path = db_path
        with connect(db_path) as conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS mock_exams (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, taken_at REAL NOT NULL, correct INTEGER NOT NULL,
                    n INTEGER NOT NULL, seconds INTEGER NOT NULL, by_area_json TEXT NOT NULL)"""
            )

    def add(self, *, correct: int, n: int, seconds: int, by_area: list[dict]) -> None:
        with connect(self._path) as conn:
            conn.execute(
                "INSERT INTO mock_exams (taken_at, correct, n, seconds, by_area_json) VALUES (?,?,?,?,?)",
                (time.time(), correct, n, seconds, json.dumps(by_area)),
            )

    def history(self) -> list[dict]:
        with connect(self._path) as conn:
            rows = conn.execute("SELECT * FROM mock_exams ORDER BY id DESC").fetchall()
        return [
            {"taken_at": r["taken_at"], "correct": r["correct"], "n": r["n"], "seconds": r["seconds"],
             "percent": round(100 * r["correct"] / r["n"]) if r["n"] else 0, "by_area": json.loads(r["by_area_json"])}
            for r in rows
        ]
