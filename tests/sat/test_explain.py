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
async def test_output_is_math_linted(tmp_path, q):
    svc = ExplanationService(tmp_path / "sat.db", llm=FakeLLM("x^2 = 4"))
    assert "$x^2 = 4$" in (await svc.explain(q, "A")).text


@pytest.mark.asyncio
async def test_unfixable_math_triggers_exactly_one_rewrite(tmp_path, q):
    llm = FakeLLM("(x*2x)^2 = y", "So $(x \\cdot 2x)^2 = y$.")
    out = await ExplanationService(tmp_path / "sat.db", llm=llm).explain(q, "A")
    assert [c[0] for c in llm.calls] == [SatTask.EXPLAIN, SatTask.MATH_REWRITE]
    assert out.text == "So $(x \\cdot 2x)^2 = y$."


@pytest.mark.asyncio
async def test_a_rewrite_that_is_still_raw_does_not_loop(tmp_path, q):
    llm = FakeLLM("(x*2x)^2 = y")
    out = await ExplanationService(tmp_path / "sat.db", llm=llm).explain(q, "A")
    assert len(llm.calls) == 2 and out.text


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
