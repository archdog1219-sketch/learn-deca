"""The mastery roadmap, computed in code from attempts and quiz results (no model, no tokens).

Each area (domain) is a short course: one box per skill, a checkpoint quiz after every full group of three skills
(when more skills follow), and an area test at the end. A skill is *done* at 4 of its last 5 answers right. Only
passing the area test *masters* the area; finishing every skill just makes the test ready. Nothing is a wall:
every checkpoint and test can be taken at any time, and any area can be skipped (remembered here).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from deeptutor.sat.attempts import Attempt
from deeptutor.sat.db import connect
from deeptutor.sat.pack import Domain, ExamPack

SKILL_WINDOW = 5
SKILL_NEEDED = 4  # of a skill's last SKILL_WINDOW answers
GROUP = 3  # skills per checkpoint
CHECKPOINT_PASS = 4  # of 5
TEST_PASS = 8  # of 10

Track = Literal["finance", "core", "mixed"]
AreaStatus = Literal["new", "learning", "quiz_ready", "mastered", "skipped"]


@dataclass(frozen=True)
class SkillProgress:
    skill_id: str
    name: str
    status: Literal["new", "learning", "done"]
    recent_correct: int
    recent_n: int


@dataclass(frozen=True)
class RoadmapItem:
    kind: Literal["skill", "checkpoint", "test"]
    id: str  # skill id, or the quiz id ("algebra:cp1", "algebra:test")
    name: str
    status: str  # skill: new|learning|done; quiz: locked|ready|passed
    recent_correct: int = 0
    recent_n: int = 0
    quiz_id: str | None = None


@dataclass(frozen=True)
class AreaProgress:
    domain_id: str
    name: str
    section: str
    status: AreaStatus
    skills: tuple[SkillProgress, ...]
    items: tuple[RoadmapItem, ...]
    current_skill: str | None  # first skill not done; None when all are


@dataclass(frozen=True)
class QuizSpec:
    quiz_id: str
    domain_id: str
    title: str
    skill_ids: list[str]
    n: int
    pass_needed: int
    hard: int  # how many of the n questions should be rated hard
    medium: int = field(default=0)


def _groups(domain: Domain) -> list[list[str]]:
    ids = [s.id for s in domain.skills]
    chunks = [ids[i : i + GROUP] for i in range(0, len(ids), GROUP)]
    return chunks


def _skill_progress(attempts: list[Attempt], domain: Domain) -> list[SkillProgress]:
    out = []
    for skill in domain.skills:
        recent = sorted((a for a in attempts if a.skill_id == skill.id), key=lambda a: a.occurred_at)[-SKILL_WINDOW:]
        right = sum(1 for a in recent if a.correct)
        done = len(recent) >= SKILL_WINDOW and right >= SKILL_NEEDED
        out.append(SkillProgress(skill.id, skill.name, "done" if done else "learning" if recent else "new", right, len(recent)))
    return out


def compute_roadmap(attempts: list[Attempt], pack: ExamPack, skipped: set[str], passed: set[str]) -> list[AreaProgress]:
    out: list[AreaProgress] = []
    for domain in pack.domains:
        skills = _skill_progress(attempts, domain)
        by_id = {s.skill_id: s for s in skills}
        chunks = _groups(domain)
        items: list[RoadmapItem] = []
        for n, chunk in enumerate(chunks):
            items += [RoadmapItem("skill", sid, by_id[sid].name, by_id[sid].status, by_id[sid].recent_correct, by_id[sid].recent_n) for sid in chunk]
            if len(chunk) == GROUP and n < len(chunks) - 1:
                qid = f"{domain.id}:cp{n + 1}"
                state = "passed" if qid in passed else "ready" if all(by_id[s].status == "done" for s in chunk) else "locked"
                items.append(RoadmapItem("checkpoint", qid, "Checkpoint", state, quiz_id=qid))
        all_done = all(s.status == "done" for s in skills)
        test_id = f"{domain.id}:test"
        mastered = test_id in passed
        items.append(RoadmapItem("test", test_id, "Area test", "passed" if mastered else "ready" if all_done else "locked", quiz_id=test_id))
        if mastered:
            status: AreaStatus = "mastered"
        elif domain.id in skipped:
            status = "skipped"
        elif all_done:
            status = "quiz_ready"
        elif any(s.status != "new" for s in skills):
            status = "learning"
        else:
            status = "new"
        current = next((s.skill_id for s in skills if s.status != "done"), None)
        out.append(AreaProgress(domain.id, domain.name, domain.section, status, tuple(skills), tuple(items), current))
    return out


def track_domains(pack: ExamPack, track: str) -> list[Domain]:
    """The order a student works through: the finance areas, the business foundations, or both (finance first)."""
    if track in ("finance", "core"):
        return [d for d in pack.domains if d.section == track]
    return list(pack.domains)


def current_area(areas: list[AreaProgress], order: list[Domain]) -> AreaProgress | None:
    """The first area in track order that is neither mastered nor skipped."""
    by_id = {a.domain_id: a for a in areas}
    return next((by_id[d.id] for d in order if by_id[d.id].status not in ("mastered", "skipped")), None)


def course_percent(areas: list[AreaProgress], order: list[Domain]) -> int:
    by_id = {a.domain_id: a for a in areas}
    total = done = 0
    for d in order:
        a = by_id[d.id]
        total += len(a.skills)
        done += len(a.skills) if a.status == "mastered" else sum(1 for s in a.skills if s.status == "done")
    return round(100 * done / total) if total else 0


def quiz_spec(pack: ExamPack, quiz_id: str) -> QuizSpec | None:
    domain_id, _, kind = quiz_id.partition(":")
    domain = next((d for d in pack.domains if d.id == domain_id), None)
    if domain is None:
        return None
    ids = [s.id for s in domain.skills]
    if kind == "test":
        return QuizSpec(quiz_id, domain.id, f"{domain.name} area test", ids, 10, TEST_PASS, hard=7, medium=2)
    if kind.startswith("cp") and kind[2:].isdigit():
        chunks = _groups(domain)
        k = int(kind[2:])
        if 1 <= k < len(chunks) and len(chunks[k - 1]) == GROUP:
            return QuizSpec(quiz_id, domain.id, f"{domain.name} checkpoint {k}", chunks[k - 1], 5, CHECKPOINT_PASS, hard=3, medium=1)
    return None


class MasteryStore:
    def __init__(self, db_path: Path):
        self._path = db_path
        with connect(db_path) as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS domain_skips (domain_id TEXT PRIMARY KEY)")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS quiz_passes (quiz_id TEXT PRIMARY KEY, correct INTEGER NOT NULL, n INTEGER NOT NULL)"
            )

    def skip(self, domain_id: str) -> None:
        with connect(self._path) as conn:
            conn.execute("INSERT OR IGNORE INTO domain_skips VALUES (?)", (domain_id,))

    def unskip(self, domain_id: str) -> None:
        with connect(self._path) as conn:
            conn.execute("DELETE FROM domain_skips WHERE domain_id=?", (domain_id,))

    def skipped(self) -> set[str]:
        with connect(self._path) as conn:
            return {r["domain_id"] for r in conn.execute("SELECT domain_id FROM domain_skips")}

    def record_quiz(self, quiz_id: str, *, correct: int, n: int, needed: int) -> bool:
        """Remember a pass (only passes are stored: a later bad try never un-passes). Returns whether it passed."""
        passed = correct >= needed
        if passed:
            with connect(self._path) as conn:
                conn.execute("INSERT OR REPLACE INTO quiz_passes VALUES (?,?,?)", (quiz_id, correct, n))
        return passed

    def passed(self) -> set[str]:
        with connect(self._path) as conn:
            return {r["quiz_id"] for r in conn.execute("SELECT quiz_id FROM quiz_passes")}
