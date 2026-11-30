"""Keep the tutor chat going when the student's AI plan runs out.

Wraps the real provider. If it reports a usage limit, a free helper model (set in the app's AI settings) answers instead, and
for a while afterwards requests go straight to the helper. The helper is a plain text model: it never calls tools.
"""

from __future__ import annotations

from typing import Any

from learndeca.services.llm.provider_core.base import LLMProvider, LLMResponse


class LimitFallbackProvider(LLMProvider):
    def __init__(self, inner: LLMProvider, helper_loader: Any = None) -> None:
        super().__init__()
        self._inner = inner
        self._helper_loader = helper_loader
        self.generation = inner.generation

    def __getattr__(self, name: str) -> Any:  # anything else (default model, close, ...) is the real provider's
        return getattr(self._inner, name)

    def get_default_model(self) -> str:
        return self._inner.get_default_model()

    async def aclose(self) -> None:
        await self._inner.aclose()

    def _helper(self):
        try:
            if self._helper_loader:
                return self._helper_loader()
            from learndeca.sat import llm as sat_llm

            return sat_llm._usable_helper(sat_llm.load_routing())
        except Exception:
            return None

    async def _ask_helper(self, messages: list[dict[str, Any]], helper: Any, on_content_delta: Any = None) -> LLMResponse | None:
        from learndeca.sat import helper as helper_mod
        from learndeca.sat.provider_text import split_messages

        system, turns = split_messages(messages)
        try:
            done = await helper_mod.call_helper(helper, system, turns)
        except helper_mod.HelperError:
            return None
        if on_content_delta:
            await on_content_delta(done.text)
        usage = {"prompt_tokens": done.input_tokens or 0, "completion_tokens": done.output_tokens or 0}
        usage["total_tokens"] = usage["prompt_tokens"] + usage["completion_tokens"]
        return LLMResponse(content=done.text, finish_reason="stop", usage=usage)

    async def _run(self, method: str, messages: list[dict[str, Any]], kwargs: dict[str, Any]) -> LLMResponse:
        """Run the turn with nothing personal allowed out: text is scrubbed as it streams and again in the final reply."""
        from learndeca.sat.privacy import StreamScrubber, scrub

        scrubbers: dict[str, tuple[StreamScrubber, Any]] = {}
        for name in ("on_content_delta", "on_reasoning_delta"):
            original = kwargs.get(name)
            if original is not None:
                scrubbers[name] = (StreamScrubber(), original)

                async def safe(piece: str, _name: str = name) -> None:
                    scrubber, send = scrubbers[_name]
                    out = scrubber.feed(piece)
                    if out:
                        await send(out)

                kwargs = {**kwargs, name: safe}
        result = await self._run_unscrubbed(method, messages, kwargs)
        for scrubber, send in scrubbers.values():
            tail = scrubber.flush()
            if tail:
                await send(tail)
        if result.content:
            result.content = scrub(result.content)
        if getattr(result, "reasoning_content", None):
            result.reasoning_content = scrub(result.reasoning_content)
        return result

    async def _run_unscrubbed(self, method: str, messages: list[dict[str, Any]], kwargs: dict[str, Any]) -> LLMResponse:
        from learndeca.sat import fallback

        helper = self._helper()
        if helper and fallback.limit_active():
            if (reply := await self._ask_helper(messages, helper, kwargs.get("on_content_delta"))) is not None:
                return reply
        try:
            result = await getattr(self._inner, method)(messages, **kwargs)
        except Exception as exc:
            if helper and fallback.looks_like_usage_limit(str(exc)):
                fallback.mark_limit()
                if (reply := await self._ask_helper(messages, helper, kwargs.get("on_content_delta"))) is not None:
                    return reply
            raise
        if helper and fallback.looks_like_usage_limit(result.content or "") and len(result.content or "") < 400 and not result.has_tool_calls:
            fallback.mark_limit()
            if (reply := await self._ask_helper(messages, helper, kwargs.get("on_content_delta"))) is not None:
                return reply
        return result

    async def chat(self, messages, tools=None, model=None, max_tokens=4096, temperature=0.7, reasoning_effort=None, tool_choice=None, **kwargs) -> LLMResponse:
        return await self._run("chat", messages, {"tools": tools, "model": model, "max_tokens": max_tokens, "temperature": temperature, "reasoning_effort": reasoning_effort, "tool_choice": tool_choice, **kwargs})

    async def chat_stream(self, messages, tools=None, model=None, max_tokens=4096, temperature=0.7, reasoning_effort=None, tool_choice=None, on_content_delta=None, on_reasoning_delta=None, **kwargs) -> LLMResponse:
        return await self._run("chat_stream", messages, {"tools": tools, "model": model, "max_tokens": max_tokens, "temperature": temperature, "reasoning_effort": reasoning_effort, "tool_choice": tool_choice, "on_content_delta": on_content_delta, "on_reasoning_delta": on_reasoning_delta, **kwargs})
