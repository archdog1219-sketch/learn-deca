"""Short blueprint-based diagnostic drawn from the bank."""

from __future__ import annotations

from dataclasses import dataclass

from deeptutor.sat.bank import BankQuestion, BankStore
from deeptutor.sat.pack import ExamPack
from deeptutor.sat.skillmap import SkillState


@dataclass
class Diagnostic:
    questions: list[BankQuestion]
    missing_skills: list[str]


def _interleaved_skill_ids(pack: ExamPack) -> list[str]:
    """One skill from each domain per round, so a short diagnostic still touches every domain."""
    rounds = max(len(d.skills) for d in pack.domains)
    return [d.skills[r].id for r in range(rounds) for d in pack.domains if r < len(d.skills)]


def build_diagnostic(
    bank: BankStore, pack: ExamPack, skill_map: dict[str, SkillState], n: int = 24
) -> Diagnostic:
    chosen: list[BankQuestion] = []
    used: set[str] = set()
    missing: list[str] = []
    for skill_id in _interleaved_skill_ids(pack):
        if len(chosen) >= n:
            break
        found = bank.pick([skill_id], exclude=used, n=1)
        if not found:
            missing.append(skill_id)
            continue
        chosen.append(found[0])
        used.add(found[0].id)
    # Extras go to the skills we know least about.
    by_need = sorted(skill_map.values(), key=lambda s: (s.confidence, s.accuracy, s.skill_id))
    progress = True
    while len(chosen) < n and progress:
        progress = False
        for state in by_need:
            if len(chosen) >= n:
                break
            found = bank.pick([state.skill_id], exclude=used, n=1)
            if found:
                chosen.append(found[0])
                used.add(found[0].id)
                progress = True
    return Diagnostic(questions=chosen, missing_skills=sorted(missing))
