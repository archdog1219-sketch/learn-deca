"""Chat through a ChatGPT or Grok subscription, using the vendor's own command-line sign-in.

A plain text model: it answers with text and never asks to call a tool. The student's sign-in stays in the vendor's app;
nothing here reads or stores it.
"""

from __future__ import annotations

import base64
import re
from typing import Any

from learndeca.services.llm.provider_core.base import LLMProvider, LLMResponse

_DATA_URL = re.compile(r"^data:image/[a-z+.-]+;base64,(?P<data>.+)$", re.IGNORECASE | re.DOTALL)


def _text_and_images(content: Any) -> tuple[str, list[bytes]]:
    if isinstance(content, str):
        return content, []
    texts: list[str] = []
    images: list[bytes] = []
    for part in content or []:
        if not isinstance(part, dict):
            continue
        if part.get("type") in ("text", "input_text"):
            texts.append(str(part.get("text") or ""))
        elif part.get("type") in ("image_url", "input_image"):
            url = part.get("image_url")
            url = url.get("url") if isinstance(url, dict) else url
            match = _DATA_URL.match(str(url or ""))
            if match:
                try:
                    images.append(base64.b64decode(match.group("data")))
                except ValueError:
                    pass
    return "\n".join(t for t in texts if t), images


class CliSubscriptionProvider(LLMProvider):
    def __init__(self, kind: str, default_model: str = "default", runner: Any = None) -> None:
        super().__init__()
        self.kind = kind
        self._default_model = default_model or "default"
        self._runner = runner

    def get_default_model(self) -> str:
        return self._default_model

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        model: str | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        reasoning_effort: str | None = None,
        tool_choice: str | dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> LLMResponse:
        from learndeca.sat import subscriptions

        system_parts: list[str] = []
        turns: list[dict[str, Any]] = []
        images: list[bytes] = []
        for message in messages:
            text, found = _text_and_images(message.get("content"))
            images.extend(found)
            role = message.get("role")
            if role == "system":
                system_parts.append(text)
            elif role == "tool":
                turns.append({"role": "user", "content": f"Tool result: {text}"})
            else:
                turns.append({"role": "assistant" if role == "assistant" else "user", "content": text})
        if not turns:
            turns = [{"role": "user", "content": ""}]
        call = subscriptions.call_codex_cli if self.kind == "chatgpt_cli" else subscriptions.call_grok_cli
        chosen = (model or self._default_model or "default").split("/")[-1]
        done = await call(self._runner or subscriptions.default_runner, chosen, "\n\n".join(p for p in system_parts if p), turns, images or None)
        usage = {"prompt_tokens": done.input_tokens or 0, "completion_tokens": done.output_tokens or 0}
        usage["total_tokens"] = usage["prompt_tokens"] + usage["completion_tokens"]
        return LLMResponse(content=done.text, finish_reason="stop", usage=usage)
