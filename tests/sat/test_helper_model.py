"""A free or local helper model can take the quick jobs (hints, short explanations) so they cost no subscription tokens."""

import json

import httpx
import pytest

from deeptutor.sat.helper import HELPER_TASKS, HelperError, HelperModel, call_helper, PRESETS
from deeptutor.sat.llm import Routing, SatTask, complete

MSGS = [{"role": "user", "content": "Give me a hint."}]


class _Usage:
    def add(self, *a):
        self.last = a


def mock(handler):
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def ok_reply(text="Think about which assets turn into cash fastest.", usage=None):
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}], "model": "gemma3", "usage": usage or {"prompt_tokens": 40, "completion_tokens": 9}})


@pytest.mark.asyncio
async def test_the_helper_is_called_like_any_openai_compatible_server():
    seen = {}

    def handler(req):
        seen["url"], seen["auth"], seen["body"] = str(req.url), req.headers.get("authorization"), json.loads(req.content)
        return ok_reply()

    out = await call_helper(HelperModel(base_url="http://localhost:11434/v1/", model="gemma3", api_key="sk-secret"), "Be brief.", MSGS, http=mock(handler))
    assert out.text.startswith("Think about") and out.model == "gemma3" and out.input_tokens == 40
    assert seen["url"] == "http://localhost:11434/v1/chat/completions" and seen["auth"] == "Bearer sk-secret"
    assert seen["body"]["model"] == "gemma3" and seen["body"]["messages"][0] == {"role": "system", "content": "Be brief."}


@pytest.mark.asyncio
async def test_a_local_server_needs_no_key():
    seen = {}

    def handler(req):
        seen["auth"] = req.headers.get("authorization")
        return ok_reply()

    await call_helper(HelperModel(base_url="http://localhost:11434/v1", model="gemma3"), "s", MSGS, http=mock(handler))
    assert seen["auth"] is None


@pytest.mark.asyncio
@pytest.mark.parametrize("response", [httpx.Response(401, text="bad key sk-secret"), httpx.Response(429, text="slow down"), httpx.Response(500, text="oops"), httpx.Response(200, json={"choices": []}), httpx.Response(200, json={"choices": [{"message": {"content": "   "}}]})])
async def test_every_failure_is_a_helper_error_that_never_shows_the_key(response):
    with pytest.raises(HelperError) as caught:
        await call_helper(HelperModel(base_url="http://x/v1", model="m", api_key="sk-secret"), "s", MSGS, http=mock(lambda r: response))
    assert "sk-secret" not in str(caught.value)


@pytest.mark.asyncio
async def test_an_unreachable_server_is_a_helper_error():
    def boom(req):
        raise httpx.ConnectError("refused")

    with pytest.raises(HelperError):
        await call_helper(HelperModel(base_url="http://localhost:1/v1", model="m"), "s", MSGS, http=mock(boom))


@pytest.mark.asyncio
async def test_quick_jobs_go_to_the_helper_and_use_no_subscription_call(monkeypatch):
    monkeypatch.delenv("SAT_FAKE_LLM", raising=False)
    subscription = []

    async def main(**kw):
        subscription.append(kw)
        return "from the subscription"

    routing = Routing(helper=HelperModel(base_url="http://localhost:11434/v1", model="gemma3"))
    out = await complete(SatTask.HINT, "s", MSGS, routing=routing, usage=_Usage(), _client=main, _helper_http=mock(lambda r: ok_reply()))
    assert out.text.startswith("Think about") and subscription == []


@pytest.mark.asyncio
async def test_hard_jobs_stay_on_the_main_model(monkeypatch):
    monkeypatch.delenv("SAT_FAKE_LLM", raising=False)
    assert SatTask.CASE_REVIEW not in HELPER_TASKS and SatTask.QUESTION_GENERATE not in HELPER_TASKS and SatTask.PDF_PARSE not in HELPER_TASKS
    called = []

    async def main(**kw):
        called.append(1)
        return "from the subscription"

    routing = Routing(helper=HelperModel(base_url="http://localhost:11434/v1", model="gemma3"))
    out = await complete(SatTask.CASE_REVIEW, "s", MSGS, routing=routing, usage=_Usage(), _client=main, _helper_http=mock(lambda r: ok_reply()))
    assert out.text == "from the subscription" and called


@pytest.mark.asyncio
async def test_if_the_helper_fails_the_student_still_gets_an_answer_from_the_main_model(monkeypatch):
    monkeypatch.delenv("SAT_FAKE_LLM", raising=False)

    async def main(**kw):
        return "from the subscription"

    routing = Routing(helper=HelperModel(base_url="http://localhost:11434/v1", model="gemma3"))
    out = await complete(SatTask.HINT, "s", MSGS, routing=routing, usage=_Usage(), _client=main, _helper_http=mock(lambda r: httpx.Response(500, text="down")))
    assert out.text == "from the subscription"


def test_presets_cover_local_and_free_hosted_options_with_no_keys_in_them():
    ids = {p["id"] for p in PRESETS}
    assert {"ollama", "gemini", "groq", "nvidia", "openrouter", "custom"} <= ids
    assert all("api_key" not in p for p in PRESETS) and next(p for p in PRESETS if p["id"] == "ollama")["needs_key"] is False


# ---- when the plan runs out ---------------------------------------------------------------------------------

from deeptutor.sat import fallback
from deeptutor.sat.llm import ClaudeUnavailable


@pytest.fixture(autouse=True)
def _fresh_limit():
    fallback.clear()
    yield
    fallback.clear()


def _hel():
    return Routing(helper=HelperModel(base_url="http://localhost:11434/v1", model="gemma3"))


@pytest.mark.asyncio
async def test_when_the_plan_runs_out_the_helper_answers_even_hard_jobs_and_later_calls_skip_the_plan(monkeypatch):
    monkeypatch.delenv("SAT_FAKE_LLM", raising=False)
    tried = []

    async def main(**kw):
        tried.append(1)
        raise RuntimeError("You've hit your usage limit")

    out = await complete(SatTask.CASE_REVIEW, "s", MSGS, routing=_hel(), usage=_Usage(), _client=main, _helper_http=mock(lambda r: ok_reply("from helper")))
    assert out.text == "from helper" and len(tried) == 1 and fallback.limit_active()
    again = await complete(SatTask.TUTOR_CHAT, "s", MSGS, routing=_hel(), usage=_Usage(), _client=main, _helper_http=mock(lambda r: ok_reply("still helper")))
    assert again.text == "still helper" and len(tried) == 1


@pytest.mark.asyncio
async def test_with_no_helper_a_usage_limit_is_still_reported_and_pictures_never_go_to_the_helper(monkeypatch):
    monkeypatch.delenv("SAT_FAKE_LLM", raising=False)

    async def main(**kw):
        raise RuntimeError("You've hit your usage limit")

    with pytest.raises(ClaudeUnavailable) as caught:
        await complete(SatTask.HINT, "s", MSGS, routing=Routing(), usage=_Usage(), _client=main)
    assert caught.value.reason == "usage_limit"
    with pytest.raises(ClaudeUnavailable):
        await complete(SatTask.IMPORT_VISION, "s", MSGS, images=[b"x"], routing=_hel(), usage=_Usage(), _client=main, _helper_http=mock(lambda r: ok_reply()))


def test_the_cooldown_ends():
    fallback.mark_limit(now=100.0)
    assert fallback.limit_active(now=101.0) and not fallback.limit_active(now=100.0 + fallback.COOLDOWN_SECONDS + 1)
    assert fallback.looks_like_usage_limit("Claude AI usage limit reached|1700") and not fallback.looks_like_usage_limit("The answer is 4")


@pytest.mark.asyncio
@pytest.mark.parametrize("url,key", [("file:///etc/passwd", ""), ("ftp://x/v1", ""), ("not a url", ""), ("http://example.com/v1", "sk-secret-1234567890")])
async def test_unsafe_helper_addresses_are_refused_before_any_request(url, key):
    def never(req):
        raise AssertionError("no request should be made")

    with pytest.raises(HelperError):
        await call_helper(HelperModel(base_url=url, model="m", api_key=key), "s", MSGS, http=mock(never))


def test_the_routing_file_with_a_key_is_readable_only_by_its_owner(tmp_path):
    import stat

    from deeptutor.sat.llm import save_routing

    path = tmp_path / "routing.json"
    save_routing(Routing(helper=HelperModel(base_url="https://x/v1", model="m", api_key="sk-secret-1234567890")), path)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
