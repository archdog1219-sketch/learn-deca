"""The team decision making case coach: generate a case, review a written response. Models are faked."""

import json

import pytest

from deeptutor.sat.case import CaseError, generate_case, review_case
from deeptutor.sat.llm import Completion, SatTask

CASE = {
    "title": "Riverbend Credit Union: a drop in young members",
    "scenario": "You are financial consultants hired by Riverbend Credit Union. Members under 30 fell 18% in two years.",
    "issues": ["Young members leave for app-only banks", "Branch hours do not match their schedules"],
    "tasks": ["Recommend how to win back young members", "Explain the financial risk of your plan"],
    "areas": ["fi", "cr"],
}
REVIEW = {
    "scores": [
        {"criterion": "Understands the case", "score": 4, "comment": "You named the main issue."},
        {"criterion": "Solution and reasoning", "score": 3, "comment": "Say why this beats the alternative."},
    ],
    "strengths": ["Clear recommendation"],
    "improvements": ["Quantify the cost"],
    "outline": "Open with the problem, give two options, recommend one with its risk.",
}


class Fake:
    def __init__(self, text):
        self.text, self.calls = text, []

    async def __call__(self, task, system, messages, **kw):
        self.calls.append((task, system, messages, kw))
        return Completion(text=self.text, model="sonnet", input_tokens=1, output_tokens=1)


@pytest.mark.asyncio
async def test_a_case_is_generated_with_a_scenario_issues_tasks_and_areas():
    llm = Fake("Sure! ```json\n" + json.dumps(CASE) + "\n```")
    case = await generate_case(llm, focus="credit unions")
    assert case.title.startswith("Riverbend") and len(case.issues) == 2 and case.areas == ["fi", "cr"]
    task, system, messages, _ = llm.calls[0]
    assert task == SatTask.CASE_GENERATE and "credit unions" in messages[-1]["content"]
    assert "Financial Services Team Decision Making" in system


@pytest.mark.asyncio
async def test_unknown_area_codes_from_the_model_are_dropped_not_fatal():
    llm = Fake(json.dumps({**CASE, "areas": ["fi", "zz"]}))
    assert (await generate_case(llm)).areas == ["fi"]


@pytest.mark.asyncio
async def test_a_reply_that_is_not_a_case_is_a_clear_error():
    with pytest.raises(CaseError):
        await generate_case(Fake("I cannot do that"))
    with pytest.raises(CaseError):
        await generate_case(Fake(json.dumps({"title": "only a title"})))


@pytest.mark.asyncio
async def test_a_review_scores_each_criterion_and_sees_the_case_and_the_response():
    llm = Fake(json.dumps(REVIEW))
    case = await generate_case(Fake(json.dumps(CASE)))
    out = await review_case(llm, case, "We recommend a mobile app and extended hours because...")
    assert [s.score for s in out.scores] == [4, 3] and out.improvements == ["Quantify the cost"]
    task, system, messages, _ = llm.calls[0]
    assert task == SatTask.CASE_REVIEW
    prompt = messages[-1]["content"]
    assert "Riverbend" in prompt and "mobile app and extended hours" in prompt


@pytest.mark.asyncio
async def test_scores_are_kept_between_one_and_five():
    bad = {**REVIEW, "scores": [{"criterion": "x", "score": 9, "comment": "c"}, {"criterion": "y", "score": 0, "comment": "c"}]}
    case = await generate_case(Fake(json.dumps(CASE)))
    out = await review_case(Fake(json.dumps(bad)), case, "response text here")
    assert [s.score for s in out.scores] == [5, 1]
