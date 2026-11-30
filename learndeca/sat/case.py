"""Team decision making case coach: a practice case, and feedback on a written response.

DECA's team event pairs the cluster exam with a case study. The student gets a scenario, a short preparation time, and
presents a recommendation to a judge. This module writes a practice case and reviews the student's notes against
typical judging criteria. The criteria are our reconstruction, not DECA's official rubric.
"""

from __future__ import annotations

from pydantic import BaseModel, ValidationError, field_validator

from learndeca.sat.jsonutil import outer_json_object
from learndeca.sat.llm import SatTask
from learndeca.sat.pack import EXAM_PACK

def _area_ids() -> set[str]:
    return {s.id for s in EXAM_PACK.skills()}


def _area_list() -> str:
    return ", ".join(f"{s.id} ({s.name})" for s in EXAM_PACK.skills() if s.id != "other")


def case_system() -> str:
    from learndeca.sat.profile import cluster_name

    return (
        f"You write practice cases for DECA Team Decision Making events in the {cluster_name()} career cluster. Reply with ONLY a JSON "
        'object: {"title": str, "scenario": str, "issues": [str], "tasks": [str], "areas": [str]}. The scenario is 150 to '
        "250 words in plain business English: who the client is, the situation, the numbers that matter, and the role the "
        "two teammates play. issues are 2 to 4 problems a strong team should spot; tasks are 2 or 3 things they must "
        f"recommend. areas are exam area codes the case exercises, chosen only from: {_area_list()}. Use a fictional company."
    )


def review_system() -> str:
    from learndeca.sat.profile import cluster_name

    return (
        f"You are a fair DECA judge for Team Decision Making in the {cluster_name()} career cluster. Score a student's written plan for the case "
        'on these criteria, each 1 to 5: "Understands the case", "Solution and reasoning", "Business and industry knowledge", '
        '"Organization and communication". Reply with ONLY a JSON object: {"scores": [{"criterion": str, "score": int, '
        '"comment": str}], "strengths": [str], "improvements": [str], "outline": str}. Comments are specific to what the '
        "student wrote, one or two sentences. outline is how a strong response would be organized, in two or three sentences. "
        "Be encouraging but honest; do not invent facts that are not in the case."
    )


class CaseError(Exception):
    """The model's reply could not be used as a case or a review."""


class CaseStudy(BaseModel):
    title: str
    scenario: str
    issues: list[str]
    tasks: list[str]
    areas: list[str] = []

    @field_validator("areas")
    @classmethod
    def _known_areas(cls, v):
        ids = _area_ids()
        return [a for a in v if a in ids]


class CriterionScore(BaseModel):
    criterion: str
    score: int
    comment: str

    @field_validator("score")
    @classmethod
    def _clamp(cls, v):
        return max(1, min(5, v))


class CaseReview(BaseModel):
    scores: list[CriterionScore]
    strengths: list[str] = []
    improvements: list[str] = []
    outline: str = ""


def _parse(model, text: str):
    blob = outer_json_object(text)
    if blob is None:
        raise CaseError("The tutor's reply was not in the expected format. Try again.")
    try:
        return model.model_validate_json(blob)
    except ValidationError as exc:
        raise CaseError("The tutor's reply was missing parts of the case. Try again.") from exc


async def generate_case(llm, focus: str | None = None) -> CaseStudy:
    ask = "Write a new practice case." + (f" Theme: {focus.strip()}." if focus and focus.strip() else "")
    done = await llm(SatTask.CASE_GENERATE, case_system(), [{"role": "user", "content": ask}])
    return _parse(CaseStudy, done.text)


async def review_case(llm, case: CaseStudy, response: str) -> CaseReview:
    prompt = (
        f"Case: {case.title}\n{case.scenario}\n\nIssues a strong team would find: {'; '.join(case.issues)}\n"
        f"Tasks: {'; '.join(case.tasks)}\n\nStudent's written plan:\n{response.strip()}"
    )
    done = await llm(SatTask.CASE_REVIEW, review_system(), [{"role": "user", "content": prompt}])
    return _parse(CaseReview, done.text)
