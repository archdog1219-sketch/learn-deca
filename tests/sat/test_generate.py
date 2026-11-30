"""The tutor writes new exam-style questions into the bank, and nothing broken or duplicated gets in."""

import json

import pytest

from deeptutor.sat.bank import BankStore
from deeptutor.sat.generate import GenerateError, generate_questions
from deeptutor.sat.llm import Completion, SatTask
from deeptutor.sat.pack import EXAM_PACK


def item(stem="A firm has current assets of $90,000 and current liabilities of $40,000. What is its current ratio?", key="B", **over):
    base = {
        "stem_latex": stem, "difficulty": "medium", "indicator": "FI: Explain the nature of liquidity ratios",
        "choices": [{"label": "A", "text_latex": "1.5"}, {"label": "B", "text_latex": "2.25"}, {"label": "C", "text_latex": "0.44"}, {"label": "D", "text_latex": "3.00"}],
        "key": key, "rationale_text": "Current ratio = Current assets ÷ Current liabilities = $90,000 ÷ $40,000 = 2.25. 1.5 is the quick ratio trap.",
    }
    base.update(over)
    return base


class Fake:
    def __init__(self, *items, raw=None):
        self.text = raw if raw is not None else json.dumps({"questions": list(items)})
        self.calls = []

    async def __call__(self, task, system, messages, **kw):
        self.calls.append((task, system, messages))
        return Completion(text=self.text, model="sonnet", input_tokens=1, output_tokens=1)


@pytest.fixture
def bank(tmp_path):
    return BankStore(tmp_path / "sat.db", EXAM_PACK)


@pytest.mark.asyncio
async def test_good_questions_are_filed_under_the_area_and_marked_as_ai_made(bank):
    fake = Fake(item(), item("A business sells 2,000 units at $15 with $10 variable cost. What is its contribution margin per unit?", key="C"))
    got = await generate_questions(fake, bank, "fi", 2)
    assert len(got.added) == 2 and not got.problems
    q = bank.get(got.added[0])
    assert q.skill_id == "fi" and q.generated is True and q.source == "AI-written" and q.key == "B" and q.indicator.startswith("FI")
    assert fake.calls[0][0] == SatTask.QUESTION_GENERATE and "fi" in fake.calls[0][2][0]["content"] or "Financial" in fake.calls[0][2][0]["content"]


@pytest.mark.asyncio
async def test_asking_twice_never_files_the_same_question_twice(bank):
    fake = Fake(item())
    await generate_questions(fake, bank, "fi", 1)
    again = await generate_questions(fake, bank, "fi", 1)
    assert again.added == [] and any("already" in p for p in again.problems)


@pytest.mark.asyncio
async def test_broken_questions_are_dropped_with_a_reason(bank):
    bad_key = item("Q1 with a bad key?", key="Z")
    two_choices = item("Q2 with two choices?", choices=[{"label": "A", "text_latex": "x"}, {"label": "B", "text_latex": "y"}])
    no_stem = item("   ")
    dup_choices = item("Q3 with repeated answers?", choices=[{"label": c, "text_latex": "same"} for c in "ABCD"])
    latex = item("Q4 uses LaTeX \\frac{1}{2}?")
    got = await generate_questions(Fake(bad_key, two_choices, no_stem, dup_choices, latex, item()), bank, "fi", 6)
    assert len(got.added) == 1 and len(got.problems) == 5


@pytest.mark.asyncio
async def test_a_reply_that_is_not_json_is_an_error_not_a_crash(bank):
    with pytest.raises(GenerateError):
        await generate_questions(Fake(raw="Sorry, I can't."), bank, "fi", 3)


@pytest.mark.asyncio
async def test_the_count_and_area_are_checked_before_asking(bank):
    fake = Fake(item())
    with pytest.raises(GenerateError):
        await generate_questions(fake, bank, "not-an-area", 3)
    await generate_questions(fake, bank, "fi", 50)           # clamped to a sensible batch, never 50 questions in one call
    assert "10" in fake.calls[0][2][0]["content"] and "50" not in fake.calls[0][2][0]["content"]
