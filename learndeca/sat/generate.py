"""The tutor writes new DECA-style multiple-choice questions into the question bank.

The bank starts small, so this lets a student grow it. Every question is checked before it is filed (four distinct choices, a
key that is one of them, plain-text numbers, not a copy of one already there) and is marked as AI-written so it is never passed
off as official exam content.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
import re
from typing import Any

from pydantic import ValidationError

from learndeca.sat.bank import BankQuestion, BankStore, Choice
from learndeca.sat.jsonutil import outer_json_object
from learndeca.sat.llm import SatTask
from learndeca.sat.pack import EXAM_PACK

MAX_BATCH = 10
LABELS = ("A", "B", "C", "D")
_LATEX = re.compile(r"\\[a-zA-Z]+|\$\$|\\\(")


class GenerateError(Exception):
    """Nothing was added. The message is safe to show the student."""


@dataclass
class Generated:
    added: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)


def _system() -> str:
    from learndeca.sat.profile import cluster_name

    return _SYSTEM.replace("{cluster}", cluster_name())


_SYSTEM = (
    "You write multiple-choice questions in the style of the DECA {cluster} career cluster exam. Reply with ONLY JSON: "
    '{"questions": [{"stem_latex": str, "difficulty": "easy"|"medium"|"hard", "indicator": "XX: a performance indicator in a few words", '
    '"choices": [{"label": "A", "text_latex": str}, ... four choices A to D], "key": "A"|"B"|"C"|"D", '
    '"rationale_text": "2 or 3 sentences: why the key is right and which tempting choice is the trap"}]}. '
    "Each question is a short business scenario or definition with exactly one correct answer; work every number out carefully "
    "so the key is correct, and make the wrong choices plausible mistakes (a wrong formula, a missed step). Vary the position "
    "of the key. Write numbers and formulas as plain text ($90,000, 15%, Quick ratio = (Current assets \u2212 Inventory) \u00f7 "
    "Current liabilities); never LaTeX. Do not copy real exam items."
)


def _clean(raw: dict[str, Any], skill_id: str) -> BankQuestion:
    stem = str(raw.get("stem_latex") or "").strip()
    if not stem:
        raise ValueError("a question had no text")
    choices = raw.get("choices")
    if not isinstance(choices, list) or len(choices) != 4:
        raise ValueError(f"'{stem[:40]}…' did not have four choices")
    parsed = [Choice(label=LABELS[i], text_latex=str((c or {}).get("text_latex") or "").strip()) for i, c in enumerate(choices)]
    if any(not c.text_latex for c in parsed) or len({c.text_latex.lower() for c in parsed}) != 4:
        raise ValueError(f"'{stem[:40]}…' had empty or repeated choices")
    key = str(raw.get("key") or "").strip().upper()
    if key not in LABELS:
        raise ValueError(f"'{stem[:40]}…' had no valid answer key")
    if _LATEX.search(stem + "".join(c.text_latex for c in parsed)):
        raise ValueError(f"'{stem[:40]}…' used LaTeX instead of plain text")
    level = raw.get("difficulty")
    digest = hashlib.sha1((stem.lower() + "|" + "|".join(c.text_latex.lower() for c in parsed)).encode()).hexdigest()[:12]
    return BankQuestion(
        id=f"gen-{digest}", skill_id=skill_id, kind="mcq", difficulty=level if level in ("easy", "medium", "hard") else None,
        stem_latex=stem, choices=parsed, key=key, source="AI-written", generated=True,
        rationale_text=str(raw.get("rationale_text") or "").strip() or None, indicator=str(raw.get("indicator") or "").strip() or None,
    )


async def generate_questions(llm, bank: BankStore, skill_id: str, n: int) -> Generated:
    try:
        skill = EXAM_PACK.skill(skill_id)
    except KeyError:
        raise GenerateError("That isn't one of the exam areas.") from None
    n = max(1, min(MAX_BATCH, int(n)))
    ask = f"Write {n} new questions for the instructional area '{skill.name}' (id {skill.id}). Mix the difficulties."
    done = await llm(SatTask.QUESTION_GENERATE, _system(), [{"role": "user", "content": ask}])
    blob = outer_json_object(done.text)
    try:
        items = json.loads(blob)["questions"] if blob else None
    except (ValueError, KeyError, TypeError):
        items = None
    if not isinstance(items, list) or not items:
        raise GenerateError("The tutor's reply wasn't in the expected format. Try again.")
    out = Generated()
    fresh: list[BankQuestion] = []
    for raw in items[:MAX_BATCH]:
        try:
            q = _clean(raw if isinstance(raw, dict) else {}, skill.id)
        except (ValueError, ValidationError) as exc:
            out.problems.append(f"Dropped a question: {exc}")
            continue
        if bank.get(q.id) is not None or q.id in {f.id for f in fresh}:
            out.problems.append(f"'{q.stem_latex[:40]}…' is already in your bank.")
            continue
        fresh.append(q)
    bank.add_many(fresh)
    out.added = [q.id for q in fresh]
    return out
