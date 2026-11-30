"""One place that wires the stores and services to a database file."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from learndeca.sat import llm as sat_llm
from learndeca.sat.attempts import AttemptStore
from learndeca.sat.bank import BankStore
from learndeca.sat.db import sat_db_path
from learndeca.sat.explain import ExplanationService
from learndeca.sat.mastery import MasteryStore
from learndeca.sat.mock import MockStore
from learndeca.sat.mistakes import MistakeStore
from learndeca.sat.pack import EXAM_PACK
from learndeca.sat.usage import UsageLog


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
