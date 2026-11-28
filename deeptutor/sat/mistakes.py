"""Why a student missed a question, in their own words, for the pattern that accuracy alone hides."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from deeptutor.sat.db import connect
from deeptutor.sat.pack import ExamPack

REASONS = {
    "misread": "Misread the question",
    "careless": "Careless slip",
    "concept": "Didn't know the concept",
    "time": "Ran out of time",
    "guess": "Guessed",
}


class MistakeStore:
    def __init__(self, db_path: Path, pack: ExamPack):
        self._path = db_path
        self._domain_of = {s.id: d.name for d in pack.domains for s in d.skills}
        with connect(db_path) as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS mistake_reasons (attempt_key TEXT PRIMARY KEY, reason TEXT NOT NULL)"
            )

    def tag(self, attempt_key: str, reason: str) -> None:
        if reason not in REASONS:
            raise ValueError(reason)
        with connect(self._path) as conn:
            if not conn.execute("SELECT 1 FROM attempts WHERE dedupe_key=?", (attempt_key,)).fetchone():
                raise KeyError(attempt_key)
            conn.execute("INSERT OR REPLACE INTO mistake_reasons VALUES (?,?)", (attempt_key, reason))

    def summary(self) -> dict:
        with connect(self._path) as conn:
            tagged = conn.execute(
                "SELECT a.skill_id, m.reason FROM mistake_reasons m JOIN attempts a ON a.dedupe_key=m.attempt_key"
            ).fetchall()
            untagged = conn.execute(
                "SELECT COUNT(*) AS n FROM attempts a WHERE a.correct=0 AND a.source='practice' "
                "AND a.dedupe_key NOT IN (SELECT attempt_key FROM mistake_reasons)"
            ).fetchone()["n"]
        by_reason = Counter(r["reason"] for r in tagged)
        by_domain: dict[str, Counter] = {}
        for r in tagged:
            by_domain.setdefault(self._domain_of.get(r["skill_id"], "Other"), Counter())[r["reason"]] += 1
        return {
            "by_reason": dict(by_reason),
            "by_domain": {d: dict(c) for d, c in by_domain.items()},
            "untagged": untagged,
        }
