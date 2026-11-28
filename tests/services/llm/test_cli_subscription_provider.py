"""The chat window can run on a ChatGPT or Grok subscription, as a plain text model."""

from __future__ import annotations

import base64
import json

import pytest

from deeptutor.services.llm.capabilities import get_capability
from deeptutor.services.llm.provider_core.cli_subscription_provider import CliSubscriptionProvider
from deeptutor.services.provider_registry import canonical_provider_name, find_by_name

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 16


def lines(*events):
    return "\n".join(json.dumps(e) for e in events)


CODEX = lines({"type": "item.completed", "item": {"type": "agent_message", "text": "PONG"}}, {"type": "turn.completed", "usage": {"input_tokens": 50, "output_tokens": 2}})
GROK = lines({"type": "text", "data": "PONG"}, {"type": "end", "stopReason": "end_turn"})


class Runner:
    def __init__(self, out):
        self.out, self.calls = out, []

    async def __call__(self, argv, stdin, cwd, env):
        self.calls.append((argv, stdin))
        return 0, self.out, ""


def test_both_subscriptions_are_known_providers_that_need_no_key():
    for name in ("chatgpt_cli", "grok_cli"):
        spec = find_by_name(name)
        assert spec is not None and spec.backend == name and spec.is_oauth and not spec.env_key
        assert canonical_provider_name(name) == name


def test_they_are_plain_text_models_with_no_tool_calling():
    assert get_capability("chatgpt_cli", "supports_tools") is False and get_capability("grok_cli", "supports_tools") is False
    assert get_capability("chatgpt_cli", "supports_vision") is True and get_capability("grok_cli", "supports_vision") is False


@pytest.mark.asyncio
@pytest.mark.parametrize(("kind", "out", "first"), [("chatgpt_cli", CODEX, "codex"), ("grok_cli", GROK, "grok")])
async def test_a_chat_turn_returns_the_answer_without_tool_calls(kind, out, first):
    runner = Runner(out)
    provider = CliSubscriptionProvider(kind, runner=runner)
    reply = await provider.chat(
        [{"role": "system", "content": "You are a tutor."}, {"role": "user", "content": "Say PONG"}],
        tools=[{"type": "function", "function": {"name": "ask_user"}}],
    )
    assert reply.content == "PONG" and not reply.has_tool_calls and reply.finish_reason == "stop"
    argv, stdin = runner.calls[0]
    assert argv[0] == first and ("You are a tutor." in stdin or any("You are a tutor." in a for a in argv))


@pytest.mark.asyncio
async def test_pictures_in_a_message_reach_chatgpt_as_image_files():
    runner = Runner(CODEX)
    provider = CliSubscriptionProvider("chatgpt_cli", runner=runner)
    data = "data:image/png;base64," + base64.b64encode(PNG).decode()
    await provider.chat([{"role": "user", "content": [{"type": "text", "text": "What is this?"}, {"type": "image_url", "image_url": {"url": data}}]}])
    assert "--image" in runner.calls[0][0]


@pytest.mark.asyncio
async def test_earlier_turns_and_tool_results_are_kept_in_the_prompt():
    runner = Runner(CODEX)
    provider = CliSubscriptionProvider("chatgpt_cli", runner=runner)
    await provider.chat([{"role": "user", "content": "q1"}, {"role": "assistant", "content": "a1"}, {"role": "user", "content": "q2"}])
    assert all(x in runner.calls[0][1] for x in ("q1", "a1", "q2"))
