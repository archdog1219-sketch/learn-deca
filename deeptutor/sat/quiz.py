"""Checkpoint and area-test question selection: hard-heavy, no repeats, with graceful shortfalls."""

from __future__ import annotations

import math
import random

from deeptutor.sat.bank import BankQuestion, BankStore
from deeptutor.sat.mastery import QuizSpec

# When a difficulty runs out, borrow from the others in this order (hard questions are what a test is for).
_FALLBACK = ("hard", "medium", "easy")


def build_quiz(bank: BankStore, spec: QuizSpec) -> list[BankQuestion]:
    want = {"hard": spec.hard, "medium": spec.medium, "easy": spec.n - spec.hard - spec.medium}
    chosen: list[BankQuestion] = []
    taken: set[str] = set()
    for level in _FALLBACK:
        got = bank.pick(spec.skill_ids, exclude=taken, n=want[level], difficulty=level)
        chosen += got
        taken |= {q.id for q in got}
    for level in _FALLBACK:  # fill any shortfall, hardest first
        if len(chosen) >= spec.n:
            break
        got = bank.pick(spec.skill_ids, exclude=taken, n=spec.n - len(chosen), difficulty=level)
        chosen += got
        taken |= {q.id for q in got}
    if len(chosen) < spec.n:  # unrated questions still count toward a quiz
        chosen += bank.pick(spec.skill_ids, exclude=taken, n=spec.n - len(chosen))
    random.shuffle(chosen)
    return chosen[: spec.n]


def pass_mark(spec: QuizSpec, asked: int) -> int:
    """The pass mark, scaled down when the bank could not supply a full quiz."""
    if asked >= spec.n:
        return spec.pass_needed
    return max(1, math.ceil(spec.pass_needed * asked / spec.n))
