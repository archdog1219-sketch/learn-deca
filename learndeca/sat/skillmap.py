"""Per-skill mastery estimate, computed in code (no model call)."""

from __future__ import annotations

from dataclasses import dataclass

from learndeca.sat.attempts import Attempt
from learndeca.sat.pack import ExamPack

HALF_LIFE_DAYS = 30.0
DAY = 86400.0
CONFIDENCE_PRIOR = 5.0


@dataclass(frozen=True)
class SkillState:
    skill_id: str
    accuracy: float
    confidence: float
    n: int


def compute_skill_map(attempts: list[Attempt], pack: ExamPack, now: float) -> dict[str, SkillState]:
    totals: dict[str, list[float]] = {s.id: [0.0, 0.0, 0] for s in pack.skills()}  # w_correct, w_total, n
    for a in attempts:
        if a.skill_id not in totals:
            continue
        age_days = max(0.0, (now - a.occurred_at) / DAY)
        w = 0.5 ** (age_days / HALF_LIFE_DAYS)
        row = totals[a.skill_id]
        row[0] += w if a.correct else 0.0
        row[1] += w
        row[2] += 1
    return {
        sid: SkillState(
            skill_id=sid,
            accuracy=(wc + 1) / (wt + 2),
            confidence=wt / (wt + CONFIDENCE_PRIOR),
            n=int(n),
        )
        for sid, (wc, wt, n) in totals.items()
    }


def weakest(skill_map: dict[str, SkillState], k: int) -> list[str]:
    seen = [s for s in skill_map.values() if s.n > 0]
    pool = seen if len(seen) >= k else seen + [s for s in skill_map.values() if s.n == 0]
    pool.sort(key=lambda s: (s.accuracy, s.confidence))
    return [s.skill_id for s in pool[:k]]
