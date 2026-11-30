import json

import pytest

from learndeca.sat.bankimport import parse_bank_pdf, plan_pages
from learndeca.sat.llm import Completion
from tests.sat.pdfutil import make_pdf

GOOD = {
    "skill_id": "fm", "kind": "mcq", "difficulty": "easy", "stem_latex": "Solve $x+1=2$.",
    "choices": [{"label": c, "text_latex": c} for c in "ABCD"], "key": "A",
}


class FakeLLM:
    def __init__(self, *batches):
        self.batches, self.calls = list(batches), []

    async def __call__(self, task, system, messages, *, images=None, confirmed=False, **kw):
        self.calls.append({"task": task, "images": images, "confirmed": confirmed})
        data = self.batches.pop(0) if len(self.batches) > 1 else self.batches[0]
        return Completion(text="Here you go:\n" + json.dumps(data), model="opus", input_tokens=1, output_tokens=1)


def test_text_pages_are_batched_and_blank_pages_go_alone(tmp_path):
    pdf = make_pdf(tmp_path / "b.pdf", ["one", "two", "three", "four", "", "six"])
    plan = plan_pages(pdf, batch=3)
    assert [(p.pages, p.has_text) for p in plan] == [([0, 1, 2], True), ([3], True), ([4], False), ([5], True)]


@pytest.mark.asyncio
async def test_text_pdf_is_parsed_with_one_call_and_cached(tmp_path):
    pdf = make_pdf(tmp_path / "b.pdf", ["Q1 text", "Q2 text"])
    llm = FakeLLM([GOOD])
    first = await parse_bank_pdf(pdf, llm, db_path=tmp_path / "sat.db", confirmed_opus=True)
    assert len(llm.calls) == 1 and llm.calls[0]["confirmed"] is True and llm.calls[0]["images"] is None
    assert len(first.questions) == 1 and first.questions[0].source == "upload:b.pdf"
    again = await parse_bank_pdf(pdf, llm, db_path=tmp_path / "sat.db", confirmed_opus=True)
    assert len(llm.calls) == 1 and [q.id for q in again.questions] == [q.id for q in first.questions]


@pytest.mark.asyncio
async def test_question_without_a_key_is_a_problem_not_a_question(tmp_path):
    pdf = make_pdf(tmp_path / "b.pdf", ["Q1"])
    bad = dict(GOOD, key="")
    out = await parse_bank_pdf(pdf, FakeLLM([bad, GOOD]), db_path=tmp_path / "sat.db", confirmed_opus=True)
    assert len(out.questions) == 1 and len(out.problems) == 1 and "key" in out.problems[0]


@pytest.mark.asyncio
async def test_unknown_skill_is_a_problem(tmp_path):
    pdf = make_pdf(tmp_path / "b.pdf", ["Q1"])
    out = await parse_bank_pdf(pdf, FakeLLM([dict(GOOD, skill_id="nope")]), db_path=tmp_path / "sat.db", confirmed_opus=True)
    assert out.questions == [] and "nope" in out.problems[0]


@pytest.mark.asyncio
async def test_blank_page_is_rendered_and_sent_as_an_image(tmp_path):
    pdf = make_pdf(tmp_path / "b.pdf", [""])
    llm = FakeLLM([GOOD])
    out = await parse_bank_pdf(pdf, llm, db_path=tmp_path / "sat.db", confirmed_opus=True)
    assert out.pages_via_vision == 1
    images = llm.calls[0]["images"]
    assert images and images[0][:8] == b"\x89PNG\r\n\x1a\n"


@pytest.mark.asyncio
async def test_more_than_three_pages_make_multiple_calls(tmp_path):
    pdf = make_pdf(tmp_path / "b.pdf", ["a", "b", "c", "d"])
    llm = FakeLLM([GOOD], [dict(GOOD, stem_latex="Solve $x+2=3$.")])
    out = await parse_bank_pdf(pdf, llm, db_path=tmp_path / "sat.db", confirmed_opus=True)
    assert len(llm.calls) == 2 and len(out.questions) == 2


@pytest.mark.asyncio
async def test_ids_are_stable_across_runs(tmp_path):
    pdf = make_pdf(tmp_path / "b.pdf", ["Q1"])
    a = await parse_bank_pdf(pdf, FakeLLM([GOOD]), db_path=tmp_path / "one.db", confirmed_opus=True)
    b = await parse_bank_pdf(pdf, FakeLLM([GOOD]), db_path=tmp_path / "two.db", confirmed_opus=True)
    assert a.questions[0].id == b.questions[0].id


def test_page_range_limits_which_pages_are_planned(tmp_path):
    pdf = make_pdf(tmp_path / "b.pdf", ["one", "two", "three", "four", "five", "six"])
    plan = plan_pages(pdf, batch=3, first_page=2, last_page=5)  # 1-based, inclusive
    assert [p.pages for p in plan] == [[1, 2, 3], [4]]


@pytest.mark.asyncio
async def test_only_the_chosen_pages_are_sent_to_the_model(tmp_path):
    pdf = make_pdf(tmp_path / "b.pdf", ["one", "two", "three", "four"])
    llm = FakeLLM([GOOD])
    await parse_bank_pdf(pdf, llm, db_path=tmp_path / "sat.db", confirmed_opus=True, first_page=4, last_page=4)
    assert len(llm.calls) == 1


@pytest.mark.asyncio
async def test_heavy_pdf_work_runs_off_the_event_loop_thread(tmp_path, monkeypatch):
    import threading

    from learndeca.sat import bankimport

    seen = []
    real = bankimport._page_texts

    def spy(*a, **k):
        seen.append(threading.current_thread() is threading.main_thread())
        return real(*a, **k)

    monkeypatch.setattr(bankimport, "_page_texts", spy)
    pdf = make_pdf(tmp_path / "b.pdf", ["Q1 text"])
    await parse_bank_pdf(pdf, FakeLLM([GOOD]), db_path=tmp_path / "sat.db", confirmed_opus=True)
    assert seen == [False]


@pytest.mark.asyncio
async def test_progress_is_reported_after_each_batch(tmp_path):
    pdf = make_pdf(tmp_path / "b.pdf", ["a", "b", "c", "d", "e", "f", "g"])  # 3 text batches of up to 3 pages
    seen = []
    await parse_bank_pdf(
        pdf, FakeLLM([GOOD]), db_path=tmp_path / "sat.db", confirmed_opus=True,
        progress=lambda done, total, preview: seen.append((done, total)),
    )
    assert seen == [(1, 3), (2, 3), (3, 3)]
