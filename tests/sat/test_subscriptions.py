"""ChatGPT and Grok through the student's own subscription (their command-line sign-in)."""

import json

import pytest

from learndeca.sat.llm import ClaudeUnavailable
from learndeca.sat.subscriptions import call_codex_cli, call_grok_cli

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 16
MSGS = [{"role": "user", "content": "Hello?"}]

# ---- ChatGPT and Grok through the student's own subscription (command-line sign-in) ---------------------------------



class CliRunner:
    def __init__(self, out="", code=0, err=""):
        self.out, self.code, self.err, self.calls = out, code, err, []

    async def __call__(self, argv, stdin, cwd, env):
        self.calls.append({"argv": argv, "stdin": stdin, "cwd": cwd, "env": env})
        return self.code, self.out, self.err


def jsonl(*events):
    return "\n".join(json.dumps(e) for e in events)


CODEX_OK = jsonl(
    {"type": "thread.started", "thread_id": "t1"},
    {"type": "item.completed", "item": {"type": "reasoning", "text": "thinking"}},
    {"type": "item.completed", "item": {"type": "agent_message", "text": "Hi from ChatGPT"}},
    {"type": "turn.completed", "usage": {"input_tokens": 1200, "cached_input_tokens": 1000, "output_tokens": 30}},
)


@pytest.mark.asyncio
async def test_chatgpt_subscription_runs_codex_read_only_with_the_prompt_on_stdin():
    runner = CliRunner(CODEX_OK)
    out = await call_codex_cli(runner, "default", "Be brief.", [{"role": "user", "content": "secret homework question"}], None)
    assert out.text == "Hi from ChatGPT" and out.input_tokens == 1200 and out.output_tokens == 30
    call = runner.calls[0]
    assert call["argv"][:2] == ["codex", "exec"] and "--json" in call["argv"] and "--skip-git-repo-check" in call["argv"]
    assert call["argv"][call["argv"].index("--sandbox") + 1] == "read-only"
    assert "-m" not in call["argv"]                                   # "default" keeps the subscription's own model
    assert "secret homework question" not in " ".join(call["argv"])  # never on the command line
    assert "Be brief." in call["stdin"] and "secret homework question" in call["stdin"]


@pytest.mark.asyncio
async def test_chatgpt_subscription_passes_a_chosen_model_and_stays_off_the_api_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-should-not-leak-0123456789")
    runner = CliRunner(CODEX_OK)
    await call_codex_cli(runner, "gpt-5-codex", "s", MSGS, None)
    argv = runner.calls[0]["argv"]
    assert argv[argv.index("-m") + 1] == "gpt-5-codex"
    assert "OPENAI_API_KEY" not in runner.calls[0]["env"]


@pytest.mark.asyncio
async def test_chatgpt_subscription_reads_pictures_through_image_files():
    runner = CliRunner(CODEX_OK)
    await call_codex_cli(runner, "default", "s", MSGS, [PNG])
    argv = runner.calls[0]["argv"]
    assert "--image" in argv and argv[argv.index("--image") + 1].endswith(".png")


@pytest.mark.asyncio
@pytest.mark.parametrize(("out", "code", "err", "reason"), [
    ("", 127, "command not found: codex", "not_installed"),
    ("", 1, "Not logged in. Run codex login", "not_logged_in"),
    (jsonl({"type": "turn.failed", "error": {"message": "You've hit your usage limit"}}), 1, "", "usage_limit"),
    (jsonl({"type": "turn.completed", "usage": {}}), 0, "", "other"),       # finished without ever answering
    ("not json at all", 0, "", "other"),
])
async def test_chatgpt_subscription_failures_become_clear_reasons(out, code, err, reason):
    with pytest.raises(ClaudeUnavailable) as caught:
        await call_codex_cli(CliRunner(out, code, err), "default", "s", MSGS, None)
    assert caught.value.reason == reason


GROK_OK = jsonl(
    {"type": "thought", "data": "private reasoning"},
    {"type": "text", "data": "Hi "},
    {"type": "text", "data": "from Grok"},
    {"type": "usage", "inputTokens": 900, "outputTokens": 12},
    {"type": "end", "stopReason": "end_turn", "sessionId": "s1"},
)


@pytest.mark.asyncio
async def test_grok_subscription_runs_the_grok_cli_without_memory_and_returns_the_answer_text():
    runner = CliRunner(GROK_OK)
    out = await call_grok_cli(runner, "default", "Be brief.", MSGS, None)
    assert out.text == "Hi from Grok"
    argv = runner.calls[0]["argv"]
    assert argv[0] == "grok" and "streaming-json" in argv and "--no-memory" in argv
    assert argv[argv.index("--rules") + 1] == "Be brief."
    assert any(a.startswith("--single=") and "Hello?" in a for a in argv)
    assert "--model" not in argv


@pytest.mark.asyncio
async def test_grok_keeps_only_the_last_block_of_text_after_a_tool_pause():
    out = await call_grok_cli(CliRunner(jsonl(
        {"type": "text", "data": "Let me check. "}, {"type": "usage"}, {"type": "text", "data": "The answer is B."},
        {"type": "end", "stopReason": "end_turn"})), "grok-4", "s", MSGS, None)
    assert out.text == "The answer is B."


@pytest.mark.asyncio
async def test_grok_cannot_read_pictures_and_says_so():
    with pytest.raises(ClaudeUnavailable) as caught:
        await call_grok_cli(CliRunner(GROK_OK), "default", "s", MSGS, [PNG])
    assert caught.value.reason == "other" and "picture" in caught.value.hint.lower()


@pytest.mark.asyncio
@pytest.mark.parametrize(("out", "code", "err", "reason"), [
    ("", 127, "command not found: grok", "not_installed"),
    ("", 1, "Please run grok login to sign in", "not_logged_in"),
    (jsonl({"type": "error", "message": "rate limit reached"}), 1, "", "usage_limit"),
    (jsonl({"type": "text", "data": "partial"}), 0, "", "other"),             # the stream stopped without an end event
])
async def test_grok_failures_become_clear_reasons(out, code, err, reason):
    with pytest.raises(ClaudeUnavailable) as caught:
        await call_grok_cli(CliRunner(out, code, err), "default", "s", MSGS, None)
    assert caught.value.reason == reason


# ---- the app's own calls use them when the student picks a subscription ---------------------------------------------

from learndeca.sat.llm import Routing, SatTask, complete  # noqa: E402


class _Usage:
    def add(self, *args):
        self.last = args


@pytest.mark.asyncio
@pytest.mark.parametrize(("mode", "first", "reply"), [
    ("chatgpt_cli", "codex", CODEX_OK),
    ("grok_cli", "grok", GROK_OK),
])
async def test_the_apps_calls_follow_the_chosen_subscription(monkeypatch, mode, first, reply):
    monkeypatch.delenv("SAT_FAKE_LLM", raising=False)
    seen = []

    async def runner(argv, stdin, cwd, env):
        seen.append(argv)
        return 0, reply, ""

    out = await complete(SatTask.EXPLAIN, "Be brief.", MSGS, routing=Routing(auth_mode=mode), usage=_Usage(), _cli_runner=runner)
    assert out.text.startswith("Hi ") and seen[0][0] == first


def test_the_routing_accepts_the_new_modes():
    assert Routing(auth_mode="chatgpt_cli").auth_mode == "chatgpt_cli" and Routing(auth_mode="grok_cli").auth_mode == "grok_cli"
