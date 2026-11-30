"""The question bank: schema plus a small SQLite store."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from learndeca.sat.db import connect
from learndeca.sat.pack import ExamPack


class Choice(BaseModel):
    label: str
    text_latex: str


class BankQuestion(BaseModel):
    id: str
    skill_id: str
    kind: Literal["mcq", "grid_in"]
    difficulty: Literal["easy", "medium", "hard"] | None = None
    stem_latex: str
    #: Reading passage / table / figure text shown beside the question, when the question has one.
    passage_latex: str | None = None
    choices: list[Choice] | None = None
    key: str
    source: str
    generated: bool = False
    #: Official explanation: text, or an image kept in the bank's image table (math and figure questions).
    rationale_text: str | None = None
    #: When true the question itself is an image (equations and figures are not text); see ``BankStore.get_image``.
    question_image: bool = False
    rationale_image: bool = False
    #: The skill the exam says this question tests, e.g. "FI:093 Explain the nature of balance sheets".
    indicator: str | None = None


def validate_question(q: BankQuestion, pack: ExamPack) -> None:
    """Raise ValueError when a question cannot be graded or filed."""
    if not q.key.strip():
        raise ValueError(f"{q.id}: question has no answer key")
    try:
        pack.skill(q.skill_id)
    except KeyError:
        raise ValueError(f"{q.id}: unknown skill {q.skill_id!r}") from None
    if q.kind == "mcq" and not q.choices:
        raise ValueError(f"{q.id}: multiple-choice question has no choices")


class BankStore:
    def __init__(self, db_path: Path, pack: ExamPack):
        self._path = db_path
        self._pack = pack
        with connect(db_path) as conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS bank_questions (
                    id TEXT PRIMARY KEY, skill_id TEXT NOT NULL, kind TEXT NOT NULL,
                    difficulty TEXT, payload_json TEXT NOT NULL,
                    generated INTEGER NOT NULL DEFAULT 0, source TEXT NOT NULL)"""
            )
            conn.execute(
                """CREATE TABLE IF NOT EXISTS bank_images (
                    question_id TEXT NOT NULL, kind TEXT NOT NULL, png BLOB NOT NULL,
                    PRIMARY KEY (question_id, kind))"""
            )

    def add_many(self, qs: list[BankQuestion]) -> int:
        for q in qs:
            validate_question(q, self._pack)
        inserted = 0
        with connect(self._path) as conn:
            for q in qs:
                cur = conn.execute(
                    "INSERT OR IGNORE INTO bank_questions VALUES (?,?,?,?,?,?,?)",
                    (q.id, q.skill_id, q.kind, q.difficulty, q.model_dump_json(), int(q.generated), q.source),
                )
                inserted += cur.rowcount
        return inserted

    def add_with_images(self, items: list[tuple[BankQuestion, dict[str, bytes]]]) -> int:
        """Add questions together with their images (kind -> PNG bytes). Existing questions are left as they are."""
        for q, _ in items:
            validate_question(q, self._pack)
        inserted = 0
        with connect(self._path) as conn:
            for q, images in items:
                cur = conn.execute(
                    "INSERT OR IGNORE INTO bank_questions VALUES (?,?,?,?,?,?,?)",
                    (q.id, q.skill_id, q.kind, q.difficulty, q.model_dump_json(), int(q.generated), q.source),
                )
                inserted += cur.rowcount
                for kind, png in images.items():
                    conn.execute("INSERT OR REPLACE INTO bank_images VALUES (?,?,?)", (q.id, kind, png))
        return inserted

    def get_image(self, qid: str, kind: str) -> bytes | None:
        with connect(self._path) as conn:
            row = conn.execute("SELECT png FROM bank_images WHERE question_id=? AND kind=?", (qid, kind)).fetchone()
        return bytes(row[0]) if row else None

    def remove_generated(self, qid: str) -> bool | None:
        """Delete an AI-written question. Returns None if it is an official question (never removed here), False if it is gone already."""
        q = self.get(qid)
        if q is None:
            return False
        if not q.generated:
            return None
        with connect(self._path) as conn:
            conn.execute("DELETE FROM bank_questions WHERE id=?", (qid,))
        return True

    def browse(
        self, *, skill_id: str | None = None, source: str | None = None, text: str | None = None, offset: int = 0, limit: int = 20
    ) -> tuple[list[BankQuestion], int]:
        """A page of the bank for looking through it: by area, by official-style or AI-made, and by words in the question. Newest first."""
        where, args = ["1=1"], []
        if skill_id:
            where.append("skill_id=?")
            args.append(skill_id)
        if source == "ai":
            where.append("COALESCE(json_extract(payload_json, '$.generated'), 0) = 1")
        elif source == "official":
            where.append("COALESCE(json_extract(payload_json, '$.generated'), 0) = 0")
        if text and text.strip():
            where.append(
                "(json_extract(payload_json, '$.stem_latex') LIKE ? ESCAPE '\\' OR json_extract(payload_json, '$.passage_latex') LIKE ? ESCAPE '\\')"
            )
            escaped = text.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            args.extend([f"%{escaped}%", f"%{escaped}%"])
        clause = " AND ".join(where)
        with connect(self._path) as conn:
            total = conn.execute(f"SELECT COUNT(*) FROM bank_questions WHERE {clause}", args).fetchone()[0]
            rows = conn.execute(
                f"SELECT payload_json FROM bank_questions WHERE {clause} ORDER BY rowid DESC LIMIT ? OFFSET ?", [*args, max(1, min(limit, 100)), max(0, offset)]
            ).fetchall()
        return [BankQuestion.model_validate_json(r[0]) for r in rows], total

    def get(self, qid: str) -> BankQuestion | None:
        with connect(self._path) as conn:
            row = conn.execute("SELECT payload_json FROM bank_questions WHERE id=?", (qid,)).fetchone()
        return BankQuestion.model_validate_json(row[0]) if row else None

    def pick(
        self, skill_ids: list[str], *, exclude: set[str], n: int, difficulty: str | None = None, official_only: bool = False
    ) -> list[BankQuestion]:
        if not skill_ids or n <= 0:
            return []
        marks = ",".join("?" * len(skill_ids))
        extra, args = ("AND difficulty=?", [*skill_ids, difficulty]) if difficulty else ("", list(skill_ids))
        if official_only:
            extra += " AND COALESCE(json_extract(payload_json, '$.generated'), 0) = 0"
        with connect(self._path) as conn:
            ids = [
                r[0]
                for r in conn.execute(
                    f"SELECT id FROM bank_questions WHERE skill_id IN ({marks}) {extra} ORDER BY RANDOM()", args
                ).fetchall()
                if r[0] not in exclude
            ][:n]
            rows = [conn.execute("SELECT payload_json FROM bank_questions WHERE id=?", (i,)).fetchone() for i in ids]
        return [BankQuestion.model_validate_json(r[0]) for r in rows]

    def counts_by_skill(self, official_only: bool = False) -> dict[str, int]:
        where = "WHERE COALESCE(json_extract(payload_json, '$.generated'), 0) = 0" if official_only else ""
        with connect(self._path) as conn:
            rows = conn.execute(f"SELECT skill_id, COUNT(*) FROM bank_questions {where} GROUP BY skill_id").fetchall()
        return {r[0]: r[1] for r in rows}
