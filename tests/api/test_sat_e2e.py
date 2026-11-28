"""One student session through the real FastAPI app (all routing, validation and auth dependencies),
with the model replaced by SAT_FAKE_LLM canned replies. Only the SQLite file and settings are redirected."""

from __future__ import annotations

from fastapi.testclient import TestClient
import pytest

from deeptutor.api.routers import sat as sat_router
from deeptutor.sat import llm as sat_llm
from deeptutor.sat import profile as sat_profile
from deeptutor.sat.claude_status import ClaudeStatus
from deeptutor.sat.services import build_services

QUESTION = {
    "id": "e2e-1", "skill_id": "fi", "kind": "mcq", "difficulty": "easy",
    "stem_latex": "If $x + 1 = 2$, what is $x$?", "key": "B", "source": "e2e",
    "choices": [{"label": c, "text_latex": f"${i}$"} for i, c in enumerate("ABCD")],
}


@pytest.fixture
def client(tmp_path, monkeypatch):
    from deeptutor.api.main import app

    monkeypatch.setenv("SAT_FAKE_LLM", "1")
    monkeypatch.setattr(sat_llm, "_routing_path", lambda: tmp_path / "routing.json")
    monkeypatch.setattr(sat_profile, "_profile_path", lambda: tmp_path / "profile.json")
    monkeypatch.setattr(sat_router, "check_claude_code", lambda: ClaudeStatus(True, True, "Signed in to Claude Code."))
    services = build_services(tmp_path / "sat.db")
    app.dependency_overrides[sat_router.get_services] = lambda: services
    yield TestClient(app)
    app.dependency_overrides.pop(sat_router.get_services, None)


def test_a_first_session_from_setup_to_practice(client, tmp_path):
    with client:  # one event loop for the whole session, so the background import job survives between requests
        _session(client, tmp_path)


def _session(client, tmp_path):
    import time

    from tests.sat.pdfutil import make_pdf
    from tests.sat.test_deca_exam import PAGES

    # first run
    profile = client.get("/api/sat/profile").json()
    assert profile["onboarded"] is False and profile["claude"]["logged_in"] is True

    # import the sample exam PDF: read in code, so no confirmation is asked for
    pdf = make_pdf(tmp_path / "exam.pdf", PAGES)
    with pdf.open("rb") as f:
        job = client.post("/api/sat/bank/import/start", files={"file": ("exam.pdf", f, "application/pdf")}).json()["job_id"]
    for _ in range(100):
        view = client.get(f"/api/sat/bank/import/jobs/{job}").json()
        if view["state"] != "running":
            break
        time.sleep(0.05)
    assert view["state"] == "done" and view["added"] == 3 and view["problems"] == []
    assert sum(client.get("/api/sat/bank/counts").json().values()) == 3

    # diagnostic and practice never reveal the key
    diag = client.post("/api/sat/diagnostic").json()
    assert len(diag["questions"]) == 3 and all("key" not in q for q in diag["questions"])
    nxt = client.post("/api/sat/practice/next", json={"track": "finance"}).json()
    assert "key" not in nxt and nxt["domain_name"]

    # a wrong answer shows the official rationale and tested skill; then a typeset explanation, cached the second time
    wrong = client.post("/api/sat/practice/answer", json={"question_id": nxt["id"], "answer": "A"}).json()
    assert wrong["correct_answer"] in "ABCD" and wrong["rationale_text"] and wrong["indicator"]
    first = client.post("/api/sat/practice/explain", json={"question_id": nxt["id"], "answer": "A"}).json()
    again = client.post("/api/sat/practice/explain", json={"question_id": nxt["id"], "answer": "A"}).json()
    assert (first["cached"], again["cached"]) == (False, True)

    # follow-up chat about the explanation
    chat = client.post("/api/sat/practice/chat", json={"question_id": nxt["id"], "answer": "A", "explanation": first["text"], "message": "why?"})
    assert chat.status_code == 200 and chat.json()["text"]

    # usage shows which models did the work
    assert {"haiku", "sonnet"} <= set(client.get("/api/sat/usage").json())

    # setup finished
    client.post("/api/sat/profile", json={"onboarded": True})
    assert client.get("/api/sat/profile").json()["onboarded"] is True
