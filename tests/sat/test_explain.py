import pytest

from deeptutor.sat.bank import BankQuestion, Choice
from deeptutor.sat.explain import ExplanationService
from deeptutor.sat.llm import OPUS_TASKS, Completion, OpusNotConfirmed, SatTask


class FakeLLM:
    def __init__(self, *texts):
        self.texts = list(texts)
        self.calls = []

    async def __call__(self, task, system, messages, *, images=None, confirmed=False, **kw):
        self.calls.append((task, messages))
        if task in OPUS_TASKS and not confirmed:
            raise OpusNotConfirmed(task.value)
        text = self.texts.pop(0) if len(self.texts) > 1 else self.texts[0]
        return Completion(text=text, model="haiku", input_tokens=1, output_tokens=1)


@pytest.fixture
def q():
    return BankQuestion(
        id="q1", skill_id="fm", kind="mcq", stem_latex="If $f(x)=2x+3$, find $f(4)$.",
        key="C", source="t", choices=[Choice(label=c, text_latex=str(i)) for i, c in enumerate("ABCD")],
    )


@pytest.mark.asyncio
async def test_second_request_for_the_same_answer_is_cached(tmp_path, q):
    llm = FakeLLM("Because $2(4)+3=11$.")
    svc = ExplanationService(tmp_path / "sat.db", llm=llm)
    first = await svc.explain(q, "B")
    second = await svc.explain(q, "B")
    assert (first.cached, second.cached) == (False, True)
    assert second.text == first.text and len(llm.calls) == 1


@pytest.mark.asyncio
async def test_a_different_wrong_answer_is_a_different_cache_key(tmp_path, q):
    llm = FakeLLM("one", "two")
    svc = ExplanationService(tmp_path / "sat.db", llm=llm)
    await svc.explain(q, "A")
    await svc.explain(q, "B")
    assert len(llm.calls) == 2


@pytest.mark.asyncio
async def test_all_correct_answers_share_one_explanation(tmp_path, q):
    llm = FakeLLM("one")
    svc = ExplanationService(tmp_path / "sat.db", llm=llm)
    await svc.explain(q, "C")
    again = await svc.explain(q, "c")
    assert again.cached and len(llm.calls) == 1


@pytest.mark.asyncio
async def test_explanations_are_plain_text_and_never_cost_a_second_model_call(tmp_path, q):
    """The DECA exam prints plain text ($90,000, 15%, words), so there is nothing to typeset or re-write."""
    text = "Quick ratio = (Current assets \u2212 Inventory) \u00f7 Current liabilities = $60,000 \u00f7 $40,000 = 1.5"
    llm = FakeLLM(text)
    out = await ExplanationService(tmp_path / "sat.db", llm=llm).explain(q, "A")
    assert out.text == text and [c[0] for c in llm.calls] == [SatTask.EXPLAIN]


def test_the_tutor_is_told_to_write_numbers_the_way_the_exam_prints_them():
    from deeptutor.sat.explain import CHAT_SYSTEM_TAIL
    from deeptutor.sat.explain_base import BASE_SYSTEM

    for text in (BASE_SYSTEM, CHAT_SYSTEM_TAIL):
        assert "plain text" in text and "$90,000" in text and "Never use LaTeX" in text


@pytest.mark.asyncio
async def test_deep_explanation_needs_confirmation(tmp_path, q):
    svc = ExplanationService(tmp_path / "sat.db", llm=FakeLLM("deep"))
    with pytest.raises(OpusNotConfirmed):
        await svc.explain(q, "A", deep=True)
    ok = await svc.explain(q, "A", deep=True, confirmed=True)
    assert ok.text == "deep"


def test_a_dont_know_answer_is_told_to_the_tutor_in_words():
    from deeptutor.sat.bank import BankQuestion, Choice
    from deeptutor.sat.explain import DONT_KNOW, ExplanationService

    q = BankQuestion(id="q", skill_id="linear-functions", kind="mcq", stem_latex="Solve.", key="B", source="t",
                     choices=[Choice(label=c, text_latex=c) for c in "ABCD"])
    prompt = ExplanationService._prompt(q, DONT_KNOW)
    assert "did not know" in prompt and DONT_KNOW not in prompt.replace("did not know", "")


def test_explanations_lead_with_the_answer_and_stay_short():
    from deeptutor.sat.explain_base import BASE_SYSTEM

    assert "no preamble" in BASE_SYSTEM and "100 words" in BASE_SYSTEM
