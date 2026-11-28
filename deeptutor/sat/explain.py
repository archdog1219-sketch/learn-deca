"""Explanations are written only after the student answers, and cached."""

from __future__ import annotations

from dataclasses import dataclass
import logging
from pathlib import Path

from deeptutor.sat import llm as sat_llm
from deeptutor.sat.bank import BankQuestion
from deeptutor.sat.db import connect
from deeptutor.sat.explain_base import BASE_SYSTEM
from deeptutor.sat.grading import grade
from deeptutor.sat.llm import SatTask
from deeptutor.sat.style import DEFAULT_STYLE, STYLES, style_system

logger = logging.getLogger(__name__)

SYSTEM = BASE_SYSTEM
#: What the app sends as the answer when the student taps "I don't know".
DONT_KNOW = "IDK"


CHAT_SYSTEM_TAIL = (
    "You wrote the explanation below for this student, and they are now asking follow-up questions about it. "
    "Answer only what they ask, in a few sentences, as the same tutor. Stay consistent with the correct answer "
    "given; if the student's idea is right, say so, and if it is wrong, say exactly where it breaks. "
    "Write numbers and formulas as plain text the way the DECA exam prints them: $90,000, 15%, 3 to 1, and formulas in words or symbols such as Quick ratio = (Current assets − Inventory) ÷ Current liabilities. Never use LaTeX, backslashes or dollar-sign math."
)
MAX_HISTORY = 12


@dataclass
class Explanation:
    text: str
    model: str
    cached: bool


class ExplanationService:
    def __init__(self, db_path: Path, llm=sat_llm.complete):
        self._path = db_path
        self._llm = llm
        with connect(db_path) as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS explanations (key TEXT PRIMARY KEY, text TEXT NOT NULL, model TEXT NOT NULL)"
            )

    @staticmethod
    def _key(q: BankQuestion, student_answer: str | None, deep: bool, style: str = DEFAULT_STYLE) -> str:
        answer = "none" if student_answer is None else student_answer.strip().upper()
        bucket = "correct" if student_answer and grade(q, student_answer) else answer
        return f"{q.id}|{bucket}|{'deep' if deep else 'std'}|{style}"

    @staticmethod
    def _prompt(q: BankQuestion, student_answer: str | None) -> str:
        choices = "\n".join(f"{c.label}. {c.text_latex}" for c in q.choices or [])
        if student_answer == DONT_KNOW:
            picked = "The student said they did not know the answer and has not picked a choice."
        else:
            picked = f"The student answered: {student_answer}." if student_answer else "The student did not answer."
        passage = f"Passage:\n{q.passage_latex}\n" if q.passage_latex else ""
        if q.question_image:
            return f"The question and its answer choices are in the attached image.\nCorrect answer: {q.key}.\n{picked}"
        return f"{passage}Question:\n{q.stem_latex}\n{choices}\nCorrect answer: {q.key}.\n{picked}"

    async def explain(
        self,
        q: BankQuestion,
        student_answer: str | None,
        *,
        deep: bool = False,
        confirmed: bool = False,
        images: list[bytes] | None = None,
        style: str = DEFAULT_STYLE,
    ) -> Explanation:
        style = style if style in STYLES else DEFAULT_STYLE
        key = self._key(q, student_answer, deep, style)
        with connect(self._path) as conn:
            row = conn.execute("SELECT text, model FROM explanations WHERE key=?", (key,)).fetchone()
        if row:
            return Explanation(text=row["text"], model=row["model"], cached=True)

        task = SatTask.DEEP_EXPLAIN if deep else SatTask.EXPLAIN
        done = await self._llm(task, style_system(style), [{"role": "user", "content": self._prompt(q, student_answer)}],
            images=images, confirmed=confirmed,
        )
        # The DECA exam is plain text, so there is nothing to typeset and no second "fix the maths" model call.
        text, model = done.text, done.model
        with connect(self._path) as conn:
            conn.execute("INSERT OR REPLACE INTO explanations VALUES (?,?,?)", (key, text, model))
        return Explanation(text=text, model=model, cached=False)

    async def chat(
        self,
        q: BankQuestion,
        student_answer: str,
        explanation: str,
        history: list[dict[str, str]],
        message: str,
        *,
        images: list[bytes] | None = None,
        style: str = DEFAULT_STYLE,
    ) -> Explanation:
        """Answer one follow-up about an explanation. Stateless: the caller owns the transcript."""
        style = style if style in STYLES else DEFAULT_STYLE
        talk = "\n".join(
            f"{'Student' if turn['role'] == 'user' else 'Tutor'}: {turn['content']}" for turn in history[-MAX_HISTORY:]
        )
        prompt = (
            f"{self._prompt(q, student_answer)}\n\nYour explanation:\n{explanation}\n\n"
            f"{'Conversation so far:' + chr(10) + talk + chr(10) + chr(10) if talk else ''}"
            f"Student: {message}\nTutor:"
        )
        system = f"{style_system(style)}\n{CHAT_SYSTEM_TAIL}"
        done = await self._llm(SatTask.TUTOR_CHAT, system, [{"role": "user", "content": prompt}], images=images)
        return Explanation(text=done.text, model=done.model, cached=False)
