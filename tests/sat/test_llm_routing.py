import pytest

from learndeca.sat import llm as sat_llm_module
from learndeca.sat.llm import (
    ClaudeUnavailable, OpusNotConfirmed, Routing, SatTask, complete, load_routing, resolve_model, save_routing,
)
from learndeca.sat.usage import UsageLog


class FakeClient:
    def __init__(self, text="hello", exc=None):
        self.text, self.exc, self.calls = text, exc, []

    async def __call__(self, **kwargs):
        self.calls.append(kwargs)
        if self.exc:
            raise self.exc
        return self.text


@pytest.fixture
def usage(tmp_path):
    return UsageLog(tmp_path / "sat.db")


def test_default_routes():
    r = Routing()
    assert resolve_model(SatTask.EXPLAIN, r) == "haiku"
    assert resolve_model(SatTask.MATH_REWRITE, r) == "haiku"
    assert resolve_model(SatTask.TUTOR_CHAT, r) == "sonnet"
    assert resolve_model(SatTask.DIAGRAM, r) == "sonnet"
    assert resolve_model(SatTask.DEEP_EXPLAIN, r) == "opus"


def test_pin_all_beats_per_task_beats_defaults():
    assert resolve_model(SatTask.EXPLAIN, Routing(per_task={"explain": "opus"})) == "opus"
    assert resolve_model(SatTask.EXPLAIN, Routing(per_task={"explain": "opus"}, pin_all="sonnet")) == "sonnet"


def test_routing_round_trips_through_disk(tmp_path):
    path = tmp_path / "routing.json"
    save_routing(Routing(pin_all="haiku", auth_mode="api_key"), path)
    assert load_routing(path) == Routing(pin_all="haiku", auth_mode="api_key")
    assert load_routing(tmp_path / "missing.json") == Routing()


@pytest.mark.asyncio
async def test_opus_task_needs_confirmation_and_never_calls_the_client(usage):
    client = FakeClient()
    with pytest.raises(OpusNotConfirmed):
        await complete(SatTask.DEEP_EXPLAIN, "sys", [{"role": "user", "content": "x"}], routing=Routing(),
                       usage=usage, _client=client)
    assert client.calls == []


@pytest.mark.asyncio
async def test_confirmed_opus_uses_the_claude_code_alias(usage):
    client = FakeClient()
    out = await complete(SatTask.DEEP_EXPLAIN, "sys", [{"role": "user", "content": "x"}], confirmed=True,
                         routing=Routing(), usage=usage, _client=client)
    assert out.text == "hello" and out.model == "opus"
    assert client.calls[0]["model"] == "claude-code/opus"


@pytest.mark.asyncio
async def test_api_key_mode_uses_api_model_ids(usage):
    client = FakeClient()
    await complete(SatTask.EXPLAIN, "sys", [{"role": "user", "content": "x"}],
                   routing=Routing(auth_mode="api_key"), usage=usage, _client=client)
    assert client.calls[0]["model"] == "claude-haiku-5-5"


@pytest.mark.asyncio
async def test_pinning_a_cheaper_model_skips_the_opus_prompt(usage):
    client = FakeClient()
    await complete(SatTask.DEEP_EXPLAIN, "sys", [{"role": "user", "content": "x"}],
                   routing=Routing(pin_all="sonnet"), usage=usage, _client=client)
    assert client.calls[0]["model"] == "claude-code/sonnet"


@pytest.mark.asyncio
async def test_image_is_passed_as_base64(usage):
    client = FakeClient()
    await complete(SatTask.DIAGRAM, "sys", [{"role": "user", "content": "x"}], images=[b"\x89PNG"],
                   routing=Routing(), usage=usage, _client=client)
    assert client.calls[0]["image_data"] == "iVBORw=="


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "message,reason",
    [
        ("Error calling Claude Code: not signed in. Run `claude`", "not_logged_in"),
        ("Error calling Claude Code: the Claude Code CLI was not found.", "not_installed"),
        ("Error calling Claude Code: usage limit reached", "usage_limit"),
        ("Error calling Claude Code: boom", "other"),
    ],
)
async def test_cli_failures_become_actionable_errors(usage, message, reason):
    for client in (FakeClient(exc=RuntimeError(message)), FakeClient(text=message)):
        with pytest.raises(ClaudeUnavailable) as err:
            await complete(SatTask.EXPLAIN, "sys", [{"role": "user", "content": "x"}], routing=Routing(),
                           usage=usage, _client=client)
        assert err.value.reason == reason and err.value.hint


@pytest.mark.asyncio
async def test_every_completion_is_logged(usage):
    await complete(SatTask.EXPLAIN, "sys", [{"role": "user", "content": "abcd" * 10}], routing=Routing(),
                   usage=usage, _client=FakeClient("x" * 40))
    totals = usage.totals()
    assert totals["haiku"]["calls"] == 1 and totals["haiku"]["input"] > 0 and totals["haiku"]["output"] > 0


@pytest.mark.asyncio
async def test_a_normal_explanation_mentioning_rates_and_limits_is_not_an_error(usage):
    text = "The rate of change near the limit reached is 3; the login page is irrelevant."
    out = await complete(SatTask.EXPLAIN, "sys", [{"role": "user", "content": "x"}], routing=Routing(),
                         usage=usage, _client=FakeClient(text))
    assert out.text == text


@pytest.mark.asyncio
async def test_claude_code_mode_names_its_provider_so_no_global_model_has_to_be_configured(usage):
    client = FakeClient()
    await complete(SatTask.EXPLAIN, "sys", [{"role": "user", "content": "x"}], routing=Routing(), usage=usage, _client=client)
    assert client.calls[0]["binding"] == "claude_code" and client.calls[0]["api_key"] == ""


@pytest.mark.asyncio
async def test_api_key_mode_uses_the_students_configured_model(usage):
    client = FakeClient()
    await complete(SatTask.EXPLAIN, "sys", [{"role": "user", "content": "x"}],
                   routing=Routing(auth_mode="api_key"), usage=usage, _client=client)
    assert "binding" not in client.calls[0] and "api_key" not in client.calls[0]


@pytest.mark.asyncio
async def test_missing_claude_sdk_fails_fast_with_an_install_hint(monkeypatch, usage):
    monkeypatch.delenv("SAT_FAKE_LLM", raising=False)
    monkeypatch.setattr(sat_llm_module, "_claude_sdk_available", lambda: False)
    calls = []

    async def real_call(**kw):
        calls.append(kw)
        return "never"

    monkeypatch.setattr("learndeca.services.llm.factory.complete", real_call)
    with pytest.raises(ClaudeUnavailable) as err:
        await complete(SatTask.EXPLAIN, "s", [{"role": "user", "content": "x"}], routing=Routing(), usage=usage)
    assert err.value.reason == "not_installed" and "claude-agent-sdk" in err.value.hint
    assert calls == []


@pytest.mark.asyncio
async def test_real_calls_keep_retries_short_so_a_student_is_never_left_waiting(monkeypatch, usage):
    monkeypatch.delenv("SAT_FAKE_LLM", raising=False)
    monkeypatch.setattr(sat_llm_module, "_claude_sdk_available", lambda: True)
    seen = {}

    async def real_call(**kw):
        seen.update(kw)
        return "ok"

    monkeypatch.setattr("learndeca.services.llm.factory.complete", real_call)
    out = await complete(SatTask.EXPLAIN, "s", [{"role": "user", "content": "x"}], routing=Routing(), usage=usage)
    assert out.text == "ok" and seen["max_retries"] == 2 and seen["binding"] == "claude_code"
