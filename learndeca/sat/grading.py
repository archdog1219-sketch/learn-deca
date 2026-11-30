"""Deterministic answer grading; no model is involved."""

from __future__ import annotations

from fractions import Fraction
import re

from learndeca.sat.bank import BankQuestion


def _as_fraction(text: str) -> Fraction | None:
    try:
        return Fraction(text.strip().replace(" ", ""))
    except (ValueError, ZeroDivisionError):
        return None


_THOUSANDS = re.compile(r"[-+]?\d{1,3}(,\d{3})+(\.\d+)?")


def _alternatives(key: str) -> list[str]:
    """A grid-in key may list several accepted forms: ``-13/6; -2.166``, ``15.75, 63/4`` or ``44 or 36``."""
    key = key.replace("\u2212", "-").strip()
    if _THOUSANDS.fullmatch(key):
        return [key.replace(",", "")]
    return [part.strip() for part in re.split(r";|,|\bor\b", key) if part.strip()]


def grade(q: BankQuestion, answer: str) -> bool:
    answer = (answer or "").strip()
    if not answer:
        return False
    if q.kind == "mcq":
        return answer.upper() == q.key.strip().upper()
    answer = answer.replace("\u2212", "-")
    if _THOUSANDS.fullmatch(answer):
        answer = answer.replace(",", "")
    given = _as_fraction(answer)
    for option in _alternatives(q.key):
        wanted = _as_fraction(option)
        if given is not None and wanted is not None:
            if given == wanted:
                return True
        elif answer.casefold() == option.casefold():
            return True
    return False
