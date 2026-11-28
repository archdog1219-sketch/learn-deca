import asyncio
import json

import pytest

from deeptutor.sat.bankjobs import ImportJobs
from deeptutor.sat.llm import ClaudeUnavailable, Completion
from tests.sat.pdfutil import make_pdf

GOOD = {
    "skill_id": "fm", "kind": "mcq", "difficulty": "easy", "stem_latex": "Solve $x+1=2$.",
    "choices": [{"label": c, "text_latex": c} for c in "ABCD"], "key": "A",
}


async def fake_llm(task, system, messages, **kw):
    return Completion(text=json.dumps([dict(GOOD, stem_latex=messages[0]["content"][:30])]), model="m", input_tokens=1, output_tokens=1)


async def wait_done(jobs, job_id):
    for _ in range(200):
        if jobs.get(job_id).state != "running":
            return jobs.get(job_id)
        await asyncio.sleep(0.01)
    raise AssertionError("job never finished")


@pytest.mark.asyncio
async def test_a_whole_pdf_is_read_in_the_background_with_progress(tmp_path):
    jobs = ImportJobs()
    pdf = make_pdf(tmp_path / "b.pdf", [f"page {i}" for i in range(7)])  # 3 batches
    job = jobs.start(pdf, fake_llm, confirmed_opus=True, db_path=tmp_path / "sat.db", filename="b.pdf")
    done = await wait_done(jobs, job.id)
    assert done.state == "done" and (done.done, done.total) == (3, 3)
    assert len(done.preview.questions) == 3 and done.error is None


@pytest.mark.asyncio
async def test_a_failure_is_reported_on_the_job_not_raised(tmp_path):
    async def broken(*a, **k):
        raise ClaudeUnavailable("not_logged_in", "Sign in to Claude Code.")

    jobs = ImportJobs()
    pdf = make_pdf(tmp_path / "b.pdf", ["x"])
    job = jobs.start(pdf, broken, confirmed_opus=True, db_path=tmp_path / "sat.db", filename="b.pdf")
    done = await wait_done(jobs, job.id)
    assert done.state == "error" and "Sign in" in done.error


@pytest.mark.asyncio
async def test_cancel_stops_a_running_job(tmp_path):
    async def slow(*a, **k):
        await asyncio.sleep(5)

    jobs = ImportJobs()
    pdf = make_pdf(tmp_path / "b.pdf", ["x"])
    job = jobs.start(pdf, slow, confirmed_opus=True, db_path=tmp_path / "sat.db", filename="b.pdf")
    await asyncio.sleep(0.05)
    jobs.cancel(job.id)
    done = await wait_done(jobs, job.id)
    assert done.state == "cancelled"
