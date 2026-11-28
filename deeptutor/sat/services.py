"""One place that wires the stores and services to a database file."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from deeptutor.sat import llm as sat_llm
from deeptutor.sat.attempts import AttemptStore
from deeptutor.sat.bank import BankStore
from deeptutor.sat.db import sat_db_path
from deeptutor.sat.explain import ExplanationService
from deeptutor.sat.mastery import MasteryStore
from deeptutor.sat.mock import MockStore
from deeptutor.sat.mistakes import MistakeStore
from deeptutor.sat.pack import EXAM_PACK
from deeptutor.sat.usage import UsageLog


@dataclass
class SatServices:
    db_path: Path
    bank: BankStore
    attempts: AttemptStore
    explanations: ExplanationService
    usage: UsageLog
    llm: Any
    mastery: MasteryStore
    mistakes: MistakeStore
    mocks: MockStore


def build_services(db_path: Path | None = None, llm: Any = None) -> SatServices:
    db_path = db_path or sat_db_path()
    usage = UsageLog(db_path)
    llm = llm or (lambda *a, **k: sat_llm.complete(*a, usage=usage, **k))
    return SatServices(
        db_path=db_path,
        bank=BankStore(db_path, EXAM_PACK),
        attempts=AttemptStore(db_path),
        explanations=ExplanationService(db_path, llm=llm),
        usage=usage,
        llm=llm,
        mastery=MasteryStore(db_path),
        mistakes=MistakeStore(db_path, EXAM_PACK),
        mocks=MockStore(db_path),
    )
