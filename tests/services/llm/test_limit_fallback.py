import httpx
import pytest

from deeptutor.sat import fallback
from deeptutor.sat.llm import HelperModel
from deeptutor.services.llm.provider_core.base import LLMProvider, LLMResponse
from deeptutor.services.llm.provider_core.limit_fallback_provider import LimitFallbackProvider
import deeptutor.sat.helper as helper_mod

MSGS = [{"role": "system", "content": "Be brief."}, {"role": "user", "content": "hi"}]


class Inner(LLMProvider):
    def __init__(self, reply=None, exc=None):
        super().__init__()
        self.reply, self.exc, self.calls = reply, exc, 0

    def get_default_model(self):
        return "m"

    async def chat(self, messages, **kw):
        self.calls += 1
        if self.exc:
            raise self.exc
        return LLMResponse(content=self.reply)

    async def chat_stream(self, messages, **kw):
        return await self.chat(messages, **kw)


@pytest.fixture(autouse=True)
def reset(monkeypatch):
    fallback.clear()

    async def fake_helper(helper, system, messages, **kw):
        from deeptutor.sat.llm import Completion

        return Completion(text="helper says hi", model="gemma", input_tokens=3, output_tokens=2)

    monkeypatch.setattr(helper_mod, "call_helper", fake_helper)
    yield
    fallback.clear()


HELPER = HelperModel(base_url="http://x/v1", model="gemma")


@pytest.mark.asyncio
async def test_a_usage_limit_error_hands_the_turn_to_the_helper_and_later_turns_skip_the_plan():
    inner = Inner(exc=RuntimeError("Claude usage limit reached"))
    p = LimitFallbackProvider(inner, helper_loader=lambda: HELPER)
    seen = []

    async def delta(t):
        seen.append(t)

    out = await p.chat_stream(MSGS, on_content_delta=delta)
    assert out.content == "helper says hi" and "".join(seen) == "helper says hi" and inner.calls == 1
    assert (await p.chat(MSGS)).content == "helper says hi" and inner.calls == 1


@pytest.mark.asyncio
async def test_a_limit_message_returned_as_text_is_also_caught():
    p = LimitFallbackProvider(Inner(reply="Error calling Claude Code: you have hit your limit"), helper_loader=lambda: HELPER)
    assert (await p.chat(MSGS)).content == "helper says hi"


@pytest.mark.asyncio
async def test_without_a_helper_nothing_changes():
    p = LimitFallbackProvider(Inner(exc=RuntimeError("usage limit")), helper_loader=lambda: None)
    with pytest.raises(RuntimeError):
        await p.chat(MSGS)
    ok = LimitFallbackProvider(Inner(reply="Normal answer"), helper_loader=lambda: HELPER)
    assert (await ok.chat(MSGS)).content == "Normal answer"


@pytest.mark.asyncio
async def test_a_dead_helper_leaves_the_original_error():
    async def down(*a, **k):
        raise helper_mod.HelperError("no")

    helper_mod.call_helper = down
    p = LimitFallbackProvider(Inner(exc=RuntimeError("usage limit")), helper_loader=lambda: HELPER)
    with pytest.raises(RuntimeError):
        await p.chat(MSGS)


# ---- nothing personal gets out ---------------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_a_reply_that_contains_an_email_is_scrubbed_in_the_final_text_and_while_streaming():
    class Leaky(Inner):
        async def chat_stream(self, messages, on_content_delta=None, **kw):
            for piece in ["Your email is jane", "doe@gm", "ail.com, ok? "]:
                if on_content_delta:
                    await on_content_delta(piece)
            return LLMResponse(content="Your email is janedoe@gmail.com, ok? ")

    seen = []

    async def delta(t):
        seen.append(t)

    p = LimitFallbackProvider(Leaky(), helper_loader=lambda: None)
    out = await p.chat_stream(MSGS, on_content_delta=delta)
    assert "janedoe" not in out.content and "janedoe" not in "".join(seen) and "gmail" not in "".join(seen)
    assert "".join(seen).startswith("Your email is [personal info removed]")
