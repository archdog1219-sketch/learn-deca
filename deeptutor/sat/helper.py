"""A helper model for the quick jobs.

Hints and short explanations are small, frequent jobs, so they can run on a free or local model instead of spending the
student's subscription. The helper is any OpenAI-compatible server: Ollama on this computer, a free Gemini or NVIDIA key, or
OpenRouter. If it is down, slow or answers badly, the job falls back to the main model, so the student is never stuck.
Hard jobs (case feedback, writing new questions, reading PDFs) always stay on the main model.
"""

from __future__ import annotations

from typing import Any

import httpx
from deeptutor.sat.llm import Completion, HelperModel, SatTask

#: Short, frequent jobs a small model does well. Everything else uses the main model.
HELPER_TASKS = frozenset({SatTask.HINT, SatTask.EXPLAIN, SatTask.TUTOR_CHAT})

#: Starting points; the student can edit every field. Model names change often, so these are only defaults.
PRESETS: list[dict[str, Any]] = [
    {"id": "ollama", "label": "Ollama, on this computer (free, private, works offline)", "base_url": "http://localhost:11434/v1", "model": "gemma3:4b", "needs_key": False,
     "help": "Install Ollama (ollama.com), then run: ollama pull gemma3:4b"},
    {"id": "gemini", "label": "Google Gemini (free key)", "base_url": "https://generativelanguage.googleapis.com/v1beta/openai", "model": "gemini-2.5-flash-lite", "needs_key": True,
     "help": "Get a free key at aistudio.google.com. The free tier has daily limits."},
    {"id": "groq", "label": "Groq (free tier, very fast)", "base_url": "https://api.groq.com/openai/v1", "model": "openai/gpt-oss-120b", "needs_key": True,
     "help": "Get a free key at console.groq.com. The free tier has per-minute and daily limits, and the model list changes."},
    {"id": "nvidia", "label": "NVIDIA NIM (free tier, includes Kimi and other open models)", "base_url": "https://integrate.api.nvidia.com/v1", "model": "moonshotai/kimi-k2-instruct", "needs_key": True,
     "help": "Get a free key at build.nvidia.com. Check the model list there, since names change."},
    {"id": "openrouter", "label": "OpenRouter (some free models)", "base_url": "https://openrouter.ai/api/v1", "model": "", "needs_key": True,
     "help": "Get a key at openrouter.ai and pick a model whose name ends in :free."},
    {"id": "custom", "label": "Another OpenAI-compatible server", "base_url": "", "model": "", "needs_key": False, "help": "Any server that speaks the OpenAI chat API."},
]


class HelperError(Exception):
    """The helper could not answer. The message never contains the key."""


def _redact(text: str, key: str) -> str:
    return text.replace(key, "***") if key else text


def _check_url(helper: HelperModel) -> None:
    """Only web addresses, and never send a key over plain http to another computer."""
    from urllib.parse import urlparse

    parts = urlparse(helper.base_url.strip())
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise HelperError("The helper's server address must start with http:// or https://.")
    local = parts.hostname in ("localhost", "127.0.0.1", "::1")
    if helper.api_key and parts.scheme == "http" and not local:
        raise HelperError("A key is only sent over https, or to a server on this computer.")


async def call_helper(helper: HelperModel, system: str, messages: list[dict[str, Any]], *, http: httpx.AsyncClient | None = None) -> Completion:
    _check_url(helper)
    url = helper.base_url.strip().rstrip("/") + "/chat/completions"
    headers = {"content-type": "application/json", **({"authorization": f"Bearer {helper.api_key}"} if helper.api_key else {})}
    payload = {"model": helper.model, "messages": [{"role": "system", "content": system}, *[{"role": m["role"], "content": str(m["content"])} for m in messages]], "stream": False}
    owned = http is None
    client = http or httpx.AsyncClient(timeout=45)
    try:
        try:
            response = await client.post(url, headers=headers, json=payload)
        except httpx.HTTPError as exc:
            raise HelperError("The helper model could not be reached.") from exc
        if response.status_code >= 400:
            raise HelperError(_redact(f"The helper model answered with an error (HTTP {response.status_code}).", helper.api_key))
        try:
            data = response.json()
            text = str(data["choices"][0]["message"]["content"] or "").strip()
        except (ValueError, KeyError, IndexError, TypeError):
            raise HelperError("The helper model sent a reply the app couldn't read.") from None
        if not text:
            raise HelperError("The helper model sent an empty reply.")
        usage = data.get("usage") or {}
        return Completion(text=text, model=str(data.get("model") or helper.model), input_tokens=usage.get("prompt_tokens"), output_tokens=usage.get("completion_tokens"))
    finally:
        if owned:
            await client.aclose()
