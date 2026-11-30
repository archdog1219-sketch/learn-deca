"""Per-task model routing on top of Learn DECA's LLM layer.

Pro-subscription use goes through the student's own Claude Code CLI (the
``claude-code/<alias>`` provider); API-key mode uses model ids directly.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass
from enum import StrEnum
import importlib.util
import json
import os
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel

from learndeca.sat.db import sat_db_path
from learndeca.sat.usage import UsageLog

Alias = Literal["haiku", "sonnet", "opus"]
_API_MODELS = {"haiku": "claude-haiku-5-5", "sonnet": "claude-sonnet-5-5", "opus": "claude-opus-5-5"}


class SatTask(StrEnum):
    EXPLAIN = "explain"
    HINT = "hint"
    TUTOR_CHAT = "tutor_chat"
    DIAGRAM = "diagram"
    DEEP_EXPLAIN = "deep_explain"
    PDF_PARSE = "pdf_parse"
    IMPORT_VISION = "import_vision"
    MATH_REWRITE = "math_rewrite"
    CASE_GENERATE = "case_generate"
    CASE_REVIEW = "case_review"
    QUESTION_GENERATE = "question_generate"


DEFAULT_ROUTES: dict[SatTask, Alias] = {
    SatTask.EXPLAIN: "haiku",
    SatTask.HINT: "haiku",
    SatTask.MATH_REWRITE: "haiku",
    SatTask.TUTOR_CHAT: "sonnet",
    SatTask.CASE_GENERATE: "sonnet",
    SatTask.CASE_REVIEW: "sonnet",
    SatTask.QUESTION_GENERATE: "sonnet",
    SatTask.DIAGRAM: "sonnet",
    SatTask.IMPORT_VISION: "sonnet",
    SatTask.DEEP_EXPLAIN: "opus",
    SatTask.PDF_PARSE: "opus",
}
OPUS_TASKS = frozenset({SatTask.DEEP_EXPLAIN, SatTask.PDF_PARSE})


class HelperModel(BaseModel):
    """A free or local OpenAI-compatible model for quick jobs (see learndeca.sat.helper)."""

    base_url: str
    model: str
    api_key: str = ""


class Routing(BaseModel):
    helper: HelperModel | None = None
    per_task: dict[str, str] = {}
    pin_all: str | None = None
    auth_mode: Literal["claude_code", "api_key", "chatgpt_cli", "grok_cli"] = "claude_code"


class OpusNotConfirmed(Exception):
    """An Opus-routed task was requested without the student's confirmation."""


class ClaudeUnavailable(Exception):
    def __init__(self, reason: Literal["not_installed", "not_logged_in", "usage_limit", "other"], hint: str):
        super().__init__(hint)
        self.reason = reason
        self.hint = hint


@dataclass
class Completion:
    text: str
    model: str
    input_tokens: int | None
    output_tokens: int | None


def _routing_path() -> Path:
    from learndeca.services.path_service import get_path_service

    return get_path_service().get_settings_file("sat_routing")


def load_routing(path: Path | None = None) -> Routing:
    path = path or _routing_path()
    try:
        return Routing.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return Routing()


def save_routing(routing: Routing, path: Path | None = None) -> None:
    path = path or _routing_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    # The helper model's key may be in here, so only this user can read the file.
    tmp = path.with_suffix(path.suffix + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as out:
        out.write(json.dumps(routing.model_dump(), indent=2))
    os.replace(tmp, path)


def resolve_model(task: SatTask, routing: Routing) -> str:
    return routing.pin_all or routing.per_task.get(task.value) or DEFAULT_ROUTES[task]


def _model_id(alias: str, routing: Routing) -> str:
    return f"claude-code/{alias}" if routing.auth_mode == "claude_code" else _API_MODELS[alias]


def _estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


_HINTS = {
    "not_logged_in": "Claude Code is not signed in. Run `claude` in a terminal, enter /login, then retry.",
    "not_installed": "Claude Code is not installed. Install it from claude.com/claude-code, then retry.",
    "usage_limit": "Your Claude usage limit was reached. Wait for it to reset, or switch to a cheaper model in Settings.",
    "other": "Claude Code returned an error. Retry; if it persists, run `claude` in a terminal to check it works.",
}


def _classify(message: str) -> ClaudeUnavailable | None:
    low = message.lower()
    if "limit" in low and ("usage" in low or "rate" in low or "reached" in low):
        reason = "usage_limit"
    elif "cli was not found" in low or "not installed" in low:
        reason = "not_installed"
    elif "not signed in" in low or "login" in low or "authenticat" in low:
        reason = "not_logged_in"
    elif low.startswith("error calling claude code"):
        reason = "other"
    else:
        return None
    return ClaudeUnavailable(reason, _HINTS[reason])  # type: ignore[arg-type]


_FAKE_EXPLANATION = "Subtract 1 from both sides of the equation, so $x = 1$."
_FAKE_QUESTION = {
    "skill_id": "fi", "kind": "mcq", "difficulty": "easy",
    "stem_latex": "If $x + 1 = 2$, what is $x$?",
    "choices": [{"label": c, "text_latex": f"${i}$"} for i, c in enumerate("ABCD")], "key": "B",
}
_FAKE_REPLIES: dict[SatTask, str] = {
    SatTask.DIAGRAM: json.dumps({"elements": [
        {"t": "point", "label": "A", "x": 0, "y": 0}, {"t": "point", "label": "B", "x": 4, "y": 0},
        {"t": "segment", "from": "A", "to": "B", "label": "4"}], "axes": False}),
    SatTask.CASE_GENERATE: json.dumps({"title": "Riverbend Credit Union", "scenario": "You advise a credit union that is losing young members.", "issues": ["Young members leave for apps"], "tasks": ["Recommend a plan"], "areas": ["fi"]}),
    SatTask.CASE_REVIEW: json.dumps({"scores": [{"criterion": "Understands the case", "score": 3, "comment": "Placeholder review used in tests"}], "strengths": ["Clear"], "improvements": ["Add numbers"], "outline": "State the problem, options, recommendation, risk."}),
    SatTask.PDF_PARSE: json.dumps([_FAKE_QUESTION]),
    SatTask.IMPORT_VISION: json.dumps([_FAKE_QUESTION]),
}


def _fake_reply(task: SatTask) -> str:
    """Canned model output for offline runs (``SAT_FAKE_LLM=1``): no Claude usage, deterministic."""
    return _FAKE_REPLIES.get(task, _FAKE_EXPLANATION)


def _claude_sdk_available() -> bool:
    return importlib.util.find_spec("claude_agent_sdk") is not None


async def _default_client(**kwargs: Any) -> str:
    from learndeca.services.llm.factory import complete as llm_complete

    if kwargs.get("binding") == "claude_code":
        if not _claude_sdk_available():
            raise ClaudeUnavailable(
                "not_installed",
                "The claude-agent-sdk package is missing. Run: pip install claude-agent-sdk, then retry.",
            )
        # Learn DECA's default is nine retries with growing backoff; a student should hear about a problem in seconds.
        kwargs.setdefault("max_retries", 2)
    return await llm_complete(**kwargs)


async def _complete_main(
    task: SatTask,
    system: str,
    messages: list[dict[str, Any]],
    *,
    images: list[bytes] | None = None,
    confirmed: bool = False,
    routing: Routing | None = None,
    usage: UsageLog | None = None,
    _client: Any = None,
    _cli_runner: Any = None,
    _helper_http: Any = None,
) -> Completion:
    routing = routing or load_routing()
    alias = resolve_model(task, routing)
    if alias == "opus" and task in OPUS_TASKS and not confirmed:
        raise OpusNotConfirmed(task.value)
    if os.environ.get("SAT_FAKE_LLM") == "1":
        text = _fake_reply(task)
        in_tok = _estimate_tokens(system + "".join(str(m["content"]) for m in messages))
        out_tok = _estimate_tokens(text)
        (usage or UsageLog(sat_db_path())).add(task.value, alias, in_tok, out_tok)
        return Completion(text=text, model=alias, input_tokens=in_tok, output_tokens=out_tok)
    if routing.helper and routing.helper.base_url.strip() and routing.helper.model.strip():
        from learndeca.sat import helper as helper_mod

        if task in helper_mod.HELPER_TASKS:
            try:
                done = await helper_mod.call_helper(routing.helper, system, messages, http=_helper_http)
                in_tok = done.input_tokens or _estimate_tokens(system + "".join(str(m["content"]) for m in messages))
                (usage or UsageLog(sat_db_path())).add(task.value, "helper:" + done.model, in_tok, done.output_tokens or _estimate_tokens(done.text))
                return Completion(text=done.text, model="helper:" + done.model, input_tokens=in_tok, output_tokens=done.output_tokens)
            except helper_mod.HelperError:
                pass  # the helper is down or unhappy: the main model answers instead
    if routing.auth_mode in ("chatgpt_cli", "grok_cli"):
        from learndeca.sat import subscriptions

        call = subscriptions.call_codex_cli if routing.auth_mode == "chatgpt_cli" else subscriptions.call_grok_cli
        done = await call(_cli_runner or subscriptions.default_runner, "default", system, messages, images)
        in_tok = done.input_tokens or _estimate_tokens(system + "".join(str(m["content"]) for m in messages))
        out_tok = done.output_tokens or _estimate_tokens(done.text)
        (usage or UsageLog(sat_db_path())).add(task.value, done.model, in_tok, out_tok)
        return Completion(text=done.text, model=done.model, input_tokens=in_tok, output_tokens=out_tok)
    client = _client or _default_client
    payload: dict[str, Any] = {
        "prompt": str(messages[-1]["content"]),
        "system_prompt": system,
        "model": _model_id(alias, routing),
        "messages": [{"role": "system", "content": system}, *messages],
        "image_data": base64.b64encode(images[0]).decode() if images else None,
    }
    if routing.auth_mode == "claude_code":
        # Naming the provider explicitly means no global "active language model" has to be configured:
        # the signed-in Claude Code CLI is the credential.
        payload["binding"] = "claude_code"
        payload["api_key"] = ""
    try:
        text = await client(**payload)
    except Exception as exc:
        if routing.auth_mode == "claude_code" and (known := _classify(str(exc))):
            raise known from exc
        raise
    if (
        routing.auth_mode == "claude_code"
        and isinstance(text, str)
        and text.lower().startswith("error calling claude code")
        and (known := _classify(text))
    ):
        raise known
    in_tok = _estimate_tokens(system + "".join(str(m["content"]) for m in messages))
    out_tok = _estimate_tokens(text)
    (usage or UsageLog(sat_db_path())).add(task.value, alias, in_tok, out_tok)
    return Completion(text=text, model=alias, input_tokens=in_tok, output_tokens=out_tok)


def _usable_helper(routing: Routing) -> HelperModel | None:
    h = routing.helper
    return h if h and h.base_url.strip() and h.model.strip() else None


async def complete(
    task: SatTask,
    system: str,
    messages: list[dict[str, Any]],
    *,
    images: list[bytes] | None = None,
    confirmed: bool = False,
    routing: Routing | None = None,
    usage: UsageLog | None = None,
    _client: Any = None,
    _cli_runner: Any = None,
    _helper_http: Any = None,
) -> Completion:
    """Ask the AI. If the student's plan has run out and a free helper is set up, the helper answers instead."""
    from learndeca.sat import fallback
    from learndeca.sat import helper as helper_mod
    from learndeca.sat.privacy import PRIVACY_RULE, scrub

    system = f"{system}\n\n{PRIVACY_RULE}"
    routing = routing or load_routing()
    helper = _usable_helper(routing)
    can_fall_back = helper is not None and not images and os.environ.get("SAT_FAKE_LLM") != "1"

    async def via_helper() -> Completion:
        done = await helper_mod.call_helper(helper, system, messages, http=_helper_http)  # type: ignore[arg-type]
        in_tok = done.input_tokens or _estimate_tokens(system + "".join(str(m["content"]) for m in messages))
        out_tok = done.output_tokens or _estimate_tokens(done.text)
        (usage or UsageLog(sat_db_path())).add(task.value, "helper:" + done.model, in_tok, out_tok)
        return Completion(text=done.text, model="helper:" + done.model, input_tokens=in_tok, output_tokens=out_tok)

    def clean(done: Completion) -> Completion:
        done.text = scrub(done.text)  # nothing personal ever reaches the student, whatever the model said
        return done

    if can_fall_back and fallback.limit_active():
        try:
            return clean(await via_helper())
        except helper_mod.HelperError:
            pass  # helper is down too: try the main model once more below
    try:
        return clean(await _complete_main(task, system, messages, images=images, confirmed=confirmed, routing=routing, usage=usage, _client=_client, _cli_runner=_cli_runner, _helper_http=_helper_http))
    except ClaudeUnavailable as exc:
        if exc.reason == "usage_limit" and can_fall_back:
            fallback.mark_limit()
            try:
                return clean(await via_helper())
            except helper_mod.HelperError:
                pass
        raise
