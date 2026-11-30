import json
import subprocess

from learndeca.sat import claude_status
from learndeca.sat.claude_status import check_claude_code


def test_missing_cli_is_reported(monkeypatch):
    monkeypatch.setattr(claude_status.shutil, "which", lambda _: None)
    status = check_claude_code()
    assert status.installed is False and status.logged_in is False and "install" in status.detail.lower()


def test_logged_in_cli(monkeypatch):
    monkeypatch.setattr(claude_status.shutil, "which", lambda _: "/bin/claude")
    out = json.dumps({"loggedIn": True, "email": "private@example.com"})
    monkeypatch.setattr(claude_status.subprocess, "run",
                        lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout=out, stderr=""))
    status = check_claude_code()
    assert status.installed and status.logged_in
    assert "private@example.com" not in status.detail


def test_logged_out_cli(monkeypatch):
    monkeypatch.setattr(claude_status.shutil, "which", lambda _: "/bin/claude")
    monkeypatch.setattr(claude_status.subprocess, "run",
                        lambda *a, **k: subprocess.CompletedProcess(a, 1, stdout=json.dumps({"loggedIn": False}), stderr=""))
    status = check_claude_code()
    assert status.installed and not status.logged_in and "claude" in status.detail


def test_cli_timeout_is_not_a_crash(monkeypatch):
    monkeypatch.setattr(claude_status.shutil, "which", lambda _: "/bin/claude")

    def boom(*a, **k):
        raise subprocess.TimeoutExpired("claude", 5)

    monkeypatch.setattr(claude_status.subprocess, "run", boom)
    assert check_claude_code().logged_in is False
