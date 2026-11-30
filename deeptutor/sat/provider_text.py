"""Turn a chat message list into a system prompt plus plain turns, for text-only models."""

from __future__ import annotations

from typing import Any


def _text(content: Any) -> str:
    if isinstance(content, str):
        return content
    return "\n".join(str(p.get("text") or "") for p in content or [] if isinstance(p, dict) and p.get("type") in ("text", "input_text"))


def split_messages(messages: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    system: list[str] = []
    turns: list[dict[str, Any]] = []
    for m in messages:
        text = _text(m.get("content"))
        role = m.get("role")
        if role == "system":
            system.append(text)
        elif role == "tool":
            turns.append({"role": "user", "content": f"Tool result: {text}"})
        else:
            turns.append({"role": "assistant" if role == "assistant" else "user", "content": text})
    return "\n\n".join(p for p in system if p), turns or [{"role": "user", "content": ""}]
