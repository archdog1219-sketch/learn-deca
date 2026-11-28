"""ChatGPT and Grok through the student's own subscription (their command-line sign-in).

Neither company sells a plain API to subscribers, so these run the vendor's own command-line app, which holds the sign-in.
Both are used as a one-shot text model: read-only, no memory, an empty working folder, and the API-key variable removed so
the subscription is what is used.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
import json
import os
import shutil
import subprocess
import tempfile
from typing import Any

from deeptutor.sat.llm import ClaudeUnavailable, Completion

Runner = Callable[[list[str], str, str, dict[str, str]], Awaitable[tuple[int, str, str]]]
Message = dict[str, Any]


async def default_runner(argv: list[str], stdin: str, cwd: str, env: dict[str, str]) -> tuple[int, str, str]:
    try:
        proc = await asyncio.create_subprocess_exec(
            *argv, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, cwd=cwd, env=env
        )
    except FileNotFoundError:
        return 127, "", f"command not found: {argv[0]}"
    try:
        out, err = await asyncio.wait_for(proc.communicate(stdin.encode()), timeout=180)
    except asyncio.TimeoutError:
        proc.kill()
        return 1, "", "timed out"
    return proc.returncode or 0, out.decode(errors="replace"), err.decode(errors="replace")


def _flatten(messages: list[Message]) -> str:
    if len(messages) == 1:
        return str(messages[0]["content"])
    turns = "\n\n".join(f"{'Student' if m['role'] == 'user' else 'Tutor'}: {m['content']}" for m in messages)
    return f"Conversation so far:\n\n{turns}\n\nReply to the student's last message."


def _classify(label: str, command: str, login_hint: str, text: str, code: int) -> ClaudeUnavailable:
    low = text.lower()
    if code == 127 or "command not found" in low or "no such file" in low:
        return ClaudeUnavailable("not_installed", f"{label} isn't installed on this computer. Install `{command}` and sign in once, or pick another provider in Settings.")
    if any(w in low for w in ("not logged in", "not signed in", "please log in", "please login", "run codex login", "grok login", "unauthorized", "401")):
        return ClaudeUnavailable("not_logged_in", f"{label} isn't signed in. {login_hint} Then try again.")
    if any(w in low for w in ("usage limit", "rate limit", "quota", "too many requests", "hit your limit")):
        return ClaudeUnavailable("usage_limit", f"{label} says you've reached its usage limit. Wait for it to reset, or switch provider in Settings.")
    return ClaudeUnavailable("other", f"{label} returned an error. Try again; if it keeps happening, run `{command}` in a terminal to check it works.")


def _jsonl(out: str) -> list[dict]:
    events = []
    for line in out.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict):
            events.append(event)
    return events


async def call_codex_cli(runner: Runner, model: str, system: str, messages: list[Message], images: list[bytes] | None) -> Completion:
    """ChatGPT through the Codex CLI (`codex login` with a ChatGPT account)."""
    workdir = tempfile.mkdtemp(prefix="learndeca-")
    argv = ["codex", "exec", "--json", "--skip-git-repo-check", "--sandbox", "read-only"]
    if model and model != "default":
        argv += ["-m", model]
    try:
        for n, png in enumerate(images or []):
            path = os.path.join(workdir, f"picture-{n}.png")
            with open(path, "wb") as handle:
                handle.write(png)
            argv += ["--image", path]
        env = {k: v for k, v in os.environ.items() if k not in ("OPENAI_API_KEY", "OPENAI_BASE_URL")}
        code, out, err = await runner(argv, f"{system}\n\n---\n\n{_flatten(messages)}", workdir, env)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    events = _jsonl(out)
    failure = next((e for e in events if e.get("type") in ("turn.failed", "error")), None)
    if failure is not None or code != 0:
        detail = str(((failure or {}).get("error") or {}).get("message") or (failure or {}).get("message") or err or out)
        raise _classify("ChatGPT (Codex)", "codex", "Run `codex login` in a terminal and sign in with your ChatGPT account.", detail, code)
    text = ""
    for e in events:
        item = e.get("item") or {}
        if e.get("type") == "item.completed" and item.get("type") == "agent_message" and item.get("text"):
            text = str(item["text"])
    if not text.strip():
        raise ClaudeUnavailable("other", "ChatGPT (Codex) finished without an answer. Try again.")
    usage = next((e.get("usage") for e in reversed(events) if e.get("type") == "turn.completed"), None) or {}
    return Completion(text, "chatgpt-subscription" if model == "default" else model, usage.get("input_tokens"), usage.get("output_tokens"))


async def call_grok_cli(runner: Runner, model: str, system: str, messages: list[Message], images: list[bytes] | None) -> Completion:
    """Grok through xAI's Grok CLI (`grok login` with a Grok account)."""
    if images:
        raise ClaudeUnavailable("other", "Grok can't read pictures here. Pick another provider in Settings for questions that are pictures.")
    argv = ["grok", "--output-format", "streaming-json", "--permission-mode", "dontAsk", "--no-memory", "--verbatim", "--rules", system]
    if model and model != "default":
        argv += ["--model", model]
    argv.append(f"--single={_flatten(messages)}")
    workdir = tempfile.mkdtemp(prefix="learndeca-")
    try:
        env = {k: v for k, v in os.environ.items() if k not in ("XAI_API_KEY", "GROK_API_KEY")}
        code, out, err = await runner(argv, "", workdir, env)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    text, fresh, ended, reason, failure = "", True, False, None, None
    for e in _jsonl(out):
        kind = e.get("type")
        if kind == "text" and isinstance(e.get("data"), str):
            text = e["data"] if fresh else text + e["data"]
            fresh = False
        elif kind in ("usage", "tool_call"):
            fresh = True
        elif kind == "end":
            ended, reason = True, e.get("stopReason") or e.get("stop_reason")
        elif kind == "error":
            failure = str(e.get("message") or "")
    if failure is not None or code != 0:
        raise _classify("Grok", "grok", "Run `grok login` in a terminal and sign in with your Grok account.", failure or err or out, code)
    if not ended or reason not in (None, "end_turn") or not text.strip():
        raise ClaudeUnavailable("other", "Grok didn't finish its answer. Try again.")
    return Completion(text, "grok-subscription" if model == "default" else model, None, None)


@dataclass(frozen=True)
class SubscriptionStatus:
    installed: bool
    logged_in: bool
    detail: str


def check_subscription(mode: str) -> SubscriptionStatus:
    """Is the ChatGPT (Codex) or Grok command-line app installed and signed in? Only asks the app; never reads account details."""
    command, install, login = {
        "chatgpt_cli": ("codex", "Install Codex (npm i -g @openai/codex), then reopen the app.", "Run `codex login` in a terminal and sign in with your ChatGPT account."),
        "grok_cli": ("grok", "Install xAI's Grok CLI, then reopen the app.", "Run `grok login` in a terminal and sign in with your Grok account."),
    }[mode]
    if not shutil.which(command):
        return SubscriptionStatus(False, False, f"{command} is not installed. {install}")
    if mode == "grok_cli":
        return SubscriptionStatus(True, True, "Grok is installed. If it asks you to sign in, run `grok login` in a terminal.")
    try:
        proc = subprocess.run([command, "login", "status"], capture_output=True, text=True, timeout=8)
    except (subprocess.TimeoutExpired, OSError):
        return SubscriptionStatus(True, False, f"Could not check your sign-in. {login}")
    if proc.returncode == 0:
        return SubscriptionStatus(True, True, "Signed in with your ChatGPT account.")
    return SubscriptionStatus(True, False, f"Not signed in. {login}")
