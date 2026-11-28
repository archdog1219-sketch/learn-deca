import json

import pytest

from deeptutor.sat.bankimport import _json_array
from deeptutor.sat.llm import OpusNotConfirmed, Routing, SatTask, complete
from deeptutor.sat.usage import UsageLog


class ExplodingClient:
    async def __call__(self, **kwargs):
        raise AssertionError("the real model client must not be called in fake mode")


@pytest.fixture
def fake(monkeypatch, tmp_path):
    monkeypatch.setenv("SAT_FAKE_LLM", "1")
    return UsageLog(tmp_path / "sat.db")


async def ask(task, usage, **kw):
    return await complete(task, "system", [{"role": "user", "content": "hi"}], routing=Routing(), usage=usage,
                          _client=ExplodingClient(), **kw)


@pytest.mark.asyncio
@pytest.mark.parametrize("task", [SatTask.EXPLAIN, SatTask.HINT, SatTask.TUTOR_CHAT, SatTask.MATH_REWRITE])
async def test_text_tasks_return_canned_typeset_math(fake, task):
    out = await ask(task, fake)
    assert "$x = 1$" in out.text


@pytest.mark.asyncio
async def test_diagram_is_a_valid_spec(fake):
    spec = json.loads((await ask(SatTask.DIAGRAM, fake)).text)
    assert spec["elements"] and all("t" in e for e in spec["elements"])


@pytest.mark.asyncio
async def test_bank_parsing_returns_a_gradable_question(fake):
    (item,) = _json_array((await ask(SatTask.PDF_PARSE, fake, confirmed=True)).text)
    assert item["key"] and item["skill_id"]


@pytest.mark.asyncio
async def test_fake_mode_still_asks_before_opus(fake):
    with pytest.raises(OpusNotConfirmed):
        await ask(SatTask.DEEP_EXPLAIN, fake)


@pytest.mark.asyncio
async def test_usage_is_still_recorded(fake):
    await ask(SatTask.EXPLAIN, fake)
    assert fake.totals()["haiku"]["calls"] == 1


@pytest.mark.asyncio
async def test_without_the_flag_the_client_is_used(monkeypatch, tmp_path):
    monkeypatch.delenv("SAT_FAKE_LLM", raising=False)
    with pytest.raises(AssertionError):
        await ask(SatTask.EXPLAIN, UsageLog(tmp_path / "sat.db"))
