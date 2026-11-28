"""Is the student's Claude Code CLI installed and signed in? (Never reads or stores account details.)"""

from __future__ import annotations

from dataclasses import dataclass
import json
import shutil
import subprocess


@dataclass(frozen=True)
class ClaudeStatus:
    installed: bool
    logged_in: bool
    detail: str


def check_claude_code() -> ClaudeStatus:
    if not shutil.which("claude"):
        return ClaudeStatus(False, False, "Claude Code is not installed. Install it from claude.com/claude-code, then reopen the app.")
    try:
        proc = subprocess.run(["claude", "auth", "status"], capture_output=True, text=True, timeout=5)
        logged_in = bool(json.loads(proc.stdout or "{}").get("loggedIn"))
    except (subprocess.TimeoutExpired, OSError, ValueError):
        return ClaudeStatus(True, False, "Could not check your Claude Code login. Run `claude` once in a terminal and sign in.")
    if logged_in:
        return ClaudeStatus(True, True, "Signed in to Claude Code.")
    return ClaudeStatus(True, False, "Not signed in. Run `claude` in a terminal and enter /login.")
