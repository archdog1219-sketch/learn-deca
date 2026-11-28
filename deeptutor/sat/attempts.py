"""Every answered question, from imports and from practice."""

from __future__ import annotations

import hashlib
from pathlib import Path

from pydantic import BaseModel, computed_field

from deeptutor.sat.db import connect


class Attempt(BaseModel):
    skill_id: str
    correct: bool
    occurred_at: float
    source: str
    question_ref: str | None = None
    student_answer: str | None = None
    correct_answer: str | None = None
    time_seconds: float | None = None
    #: When set, identifies the attempt instead of the timestamp (imports with stable content ids).
    dedupe_seed: str | None = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def dedupe_key(self) -> str:
        if self.dedupe_seed:
            return hashlib.sha1(self.dedupe_seed.encode()).hexdigest()
        raw = "|".join(
            str(x) for x in (self.source, self.question_ref, self.skill_id, self.occurred_at, self.student_answer)
        )
        return hashlib.sha1(raw.encode()).hexdigest()


class AttemptStore:
    def __init__(self, db_path: Path):
        self._path = db_path
        with connect(db_path) as conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS attempts (
                    dedupe_key TEXT PRIMARY KEY, skill_id TEXT NOT NULL, correct INTEGER NOT NULL,
                    occurred_at REAL NOT NULL, source TEXT NOT NULL, question_ref TEXT,
                    student_answer TEXT, correct_answer TEXT, time_seconds REAL)"""
            )

    def add_many(self, attempts: list[Attempt]) -> int:
        inserted = 0
        with connect(self._path) as conn:
            for a in attempts:
                cur = conn.execute(
                    "INSERT OR IGNORE INTO attempts VALUES (?,?,?,?,?,?,?,?,?)",
                    (a.dedupe_key, a.skill_id, int(a.correct), a.occurred_at, a.source,
                     a.question_ref, a.student_answer, a.correct_answer, a.time_seconds),
                )
                inserted += cur.rowcount
        return inserted

    def all(self) -> list[Attempt]:
        with connect(self._path) as conn:
            rows = conn.execute("SELECT * FROM attempts ORDER BY occurred_at").fetchall()
        return [
            Attempt(skill_id=r["skill_id"], correct=bool(r["correct"]), occurred_at=r["occurred_at"],
                    source=r["source"], question_ref=r["question_ref"], student_answer=r["student_answer"],
                    correct_answer=r["correct_answer"], time_seconds=r["time_seconds"])
            for r in rows
        ]
