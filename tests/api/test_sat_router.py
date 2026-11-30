"""HTTP contract of /api/sat. Models are faked; nothing here calls Claude."""

from __future__ import annotations

import json

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from learndeca.api.routers import sat as sat_router
from learndeca.sat import llm as sat_llm
from learndeca.sat import profile as sat_profile
from learndeca.sat.bank import BankQuestion, Choice
from learndeca.sat.claude_status import ClaudeStatus
from learndeca.sat.llm import ClaudeUnavailable, Completion, OpusNotConfirmed
from learndeca.sat.services import build_services

HISTORY = json.dumps({
    "schema": "sat-history/v1", "source": "compass",
    "attempts": [{"test_or_set": "T1", "section": "math", "domain": "Algebra", "skill": "Linear functions",
                  "correct": False, "student_answer": "A", "correct_answer": "B"}],
})


def question(qid="q1", skill="fm"):
    return BankQuestion(id=qid, skill_id=skill, kind="mcq", stem_latex="Solve $x+1=2$.", key="B", source="t",
                        choices=[Choice(label=c, text_latex=c) for c in "ABCD"])


class FakeLLM:
    def __init__(self, text="Because $x=1$.", exc=None):
        self.text, self.exc = text, exc

    async def __call__(self, task, system, messages, **kw):
        if self.exc:
            raise self.exc
        return Completion(text=self.text, model="haiku", input_tokens=1, output_tokens=1)


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(sat_llm, "_routing_path", lambda: tmp_path / "routing.json")
    monkeypatch.setattr(sat_profile, "_profile_path", lambda: tmp_path / "profile.json")
    monkeypatch.setattr(sat_router, "check_claude_code", lambda: ClaudeStatus(True, True, "ok"))
    holder = {"llm": FakeLLM()}
    services = build_services(tmp_path / "sat.db", llm=lambda *a, **k: holder["llm"](*a, **k))
    app = FastAPI()
    app.include_router(sat_router.router, prefix="/api/sat")
    app.dependency_overrides[sat_router.get_services] = lambda: services
    return TestClient(app), services, holder


def test_profile_round_trips_and_reports_claude_status(env):
    client, *_ = env
    first = client.get("/api/sat/profile").json()
    assert first["onboarded"] is False and first["claude"]["logged_in"] is True
    client.post("/api/sat/profile", json={"onboarded": True, "source": "compass", "auth_mode": "api_key"})
    again = client.get("/api/sat/profile").json()
    assert (again["onboarded"], again["source"], again["auth_mode"]) == (True, "compass", "api_key")











def test_practice_never_leaks_the_key_and_records_the_attempt(env):
    client, services, _ = env
    services.bank.add_many([question()])
    nxt = client.post("/api/sat/practice/next", json={"skill_ids": [], "exclude": []}).json()
    assert nxt["id"] == "q1" and "key" not in nxt
    wrong = client.post("/api/sat/practice/answer", json={"question_id": "q1", "answer": "A", "time_seconds": 12}).json()
    assert (wrong["correct"], wrong["correct_answer"]) == (False, "B")
    right = client.post("/api/sat/practice/answer", json={"question_id": "q1", "answer": "b", "time_seconds": 9}).json()
    assert right["correct"] is True
    assert [a.correct for a in services.attempts.all()] == [False, True]


def test_empty_bank_is_a_clear_404(env):
    client, *_ = env
    r = client.post("/api/sat/practice/next", json={"skill_ids": [], "exclude": []})
    assert r.status_code == 404 and r.json()["detail"]["code"] == "bank_empty"


def test_explain_requires_an_answer_and_returns_linted_text(env):
    client, services, _ = env
    services.bank.add_many([question()])
    assert client.post("/api/sat/practice/explain", json={"question_id": "q1", "answer": ""}).status_code == 422
    ok = client.post("/api/sat/practice/explain", json={"question_id": "q1", "answer": "A"}).json()
    assert ok["text"] == "Because $x=1$." and ok["cached"] is False


def test_explain_surfaces_a_logged_out_cli_as_503_with_a_hint(env):
    client, services, holder = env
    services.bank.add_many([question()])
    holder["llm"] = FakeLLM(exc=ClaudeUnavailable("not_logged_in", "Run claude and /login"))
    r = client.post("/api/sat/practice/explain", json={"question_id": "q1", "answer": "A"})
    assert r.status_code == 503
    assert r.json()["detail"] == {"code": "not_logged_in", "hint": "Run claude and /login"}


def test_diagnostic_and_skillmap(env):
    client, services, _ = env
    services.bank.add_many([question("a"), question("b", "pd")])
    diag = client.post("/api/sat/diagnostic").json()
    assert {q["id"] for q in diag["questions"]} == {"a", "b"} and "fm" not in diag["missing_skills"]
    assert all("key" not in q for q in diag["questions"])
    rows = client.get("/api/sat/skillmap").json()["skills"]
    assert len(rows) == 16 and {"id", "name", "domain", "accuracy", "confidence", "n"} <= set(rows[0])


def test_bank_import_preview_and_commit(env, monkeypatch):
    client, services, _ = env

    async def fake_parse(path, llm=None, **kw):
        from learndeca.sat.bankimport import BankImportPreview

        return BankImportPreview(questions=[question("up1")], problems=["page 2: bad"], pages_via_vision=0)

    monkeypatch.setattr(sat_router, "parse_bank_pdf", fake_parse)
    r = client.post("/api/sat/bank/import/preview", files={"file": ("bank.pdf", b"%PDF-1.4", "application/pdf")})
    body = r.json()
    assert r.status_code == 200 and len(body["questions"]) == 1 and body["problems"] == ["page 2: bad"]
    committed = client.post("/api/sat/bank/import/commit", json={"questions": body["questions"]}).json()
    assert committed == {"inserted": 1} and client.get("/api/sat/bank/counts").json() == {"fm": 1}


def test_routing_settings_and_usage(env):
    client, *_ = env
    assert client.get("/api/sat/settings/routing").json()["pin_all"] is None
    client.put("/api/sat/settings/routing", json={"per_task": {"explain": "sonnet"}, "pin_all": None, "auth_mode": "claude_code"})
    assert client.get("/api/sat/settings/routing").json()["per_task"] == {"explain": "sonnet"}
    assert client.get("/api/sat/usage").json() == {}


def test_the_real_app_mounts_the_sat_router():
    from learndeca.api.main import app
    from tests.api.route_introspection import iter_effective_route_paths

    paths = set(iter_effective_route_paths(app))
    assert {"/api/sat/profile", "/api/sat/practice/answer"} <= paths


PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32














def test_whiteboard_review_unknown_question_is_404(env):
    client, *_ = env
    r = client.post(
        "/api/sat/whiteboard/review",
        data={"question_id": "missing", "summary": "x"},
        files={"image": ("board.png", PNG, "image/png")},
    )
    assert r.status_code == 404


def test_practice_skips_answered_questions_and_recycles_when_all_are_done(env):
    client, services, _ = env
    services.bank.add_many([question("q1"), question("q2")])
    ask = lambda: client.post("/api/sat/practice/next", json={"skill_ids": [], "exclude": []}).json()["id"]
    first = ask()
    client.post("/api/sat/practice/answer", json={"question_id": first, "answer": "B"})
    second = ask()
    assert second != first
    client.post("/api/sat/practice/answer", json={"question_id": second, "answer": "B"})
    assert ask() in {"q1", "q2"}  # everything answered: recycle, not bank_empty


def test_whole_pdf_import_runs_as_a_polled_job(env, monkeypatch):
    import time

    from learndeca.sat.bankimport import BankImportPreview

    client, services, _ = env

    async def fake_parse(path, llm, **kw):
        kw["progress"](1, 1, BankImportPreview(questions=[question("j1")]))
        return BankImportPreview(questions=[question("j1")], problems=[], pages_via_vision=0)

    monkeypatch.setattr("learndeca.sat.bankjobs.parse_bank_pdf", fake_parse)
    files = {"file": ("big.pdf", b"%PDF-1.4", "application/pdf")}
    with client:
        needs = client.post("/api/sat/bank/import/start", files=files)
        assert needs.status_code == 409 and needs.json()["detail"]["code"] == "opus_confirmation_required"
        job_id = client.post("/api/sat/bank/import/start?confirmed_opus=true", files=files).json()["job_id"]
        for _ in range(100):
            view = client.get(f"/api/sat/bank/import/jobs/{job_id}").json()
            if view["state"] != "running":
                break
            time.sleep(0.02)
    assert view["state"] == "done" and view["found"] == 1 and view["questions"][0]["id"] == "j1"
    assert client.get("/api/sat/bank/import/jobs/nope").status_code == 404


def test_official_rationale_and_picture_come_back_with_the_answer(env):
    client, services, _ = env
    q = question("cb1")
    q.rationale_text = "Choice B is correct because it is."
    q.question_image = True
    q.choices = [Choice(label=c, text_latex="") for c in "ABCD"]
    services.bank.add_with_images([(q, {"question": b"\x89PNG-q"})])
    nxt = client.post("/api/sat/practice/next", json={"skill_ids": [], "exclude": []}).json()
    assert nxt["image"] is True and nxt["stem_latex"] == "Solve $x+1=2$."
    done = client.post("/api/sat/practice/answer", json={"question_id": "cb1", "answer": "B"}).json()
    assert done["rationale_text"] == "Choice B is correct because it is." and done["rationale_image"] is False
    img = client.get("/api/sat/bank/image/cb1/question")
    assert img.status_code == 200 and img.headers["content-type"] == "image/png" and img.content == b"\x89PNG-q"
    assert client.get("/api/sat/bank/image/cb1/rationale").status_code == 404
    assert client.get("/api/sat/bank/image/cb1/other").status_code == 422





# ---- tutor style, mistake reasons, domain mastery --------------------------

def test_tutor_style_is_saved_in_the_profile_and_reaches_the_explanation(env):
    client, services, holder = env
    services.bank.add_many([question()])
    assert client.get("/api/sat/profile").json()["tutor_style"] == "coach"
    assert client.post("/api/sat/profile", json={"tutor_style": "strict"}).json()["tutor_style"] == "strict"
    assert client.post("/api/sat/profile", json={"tutor_style": "pirate"}).status_code == 422
    seen = []

    class Spy(FakeLLM):
        async def __call__(self, task, system, messages, **kw):
            seen.append(system)
            return await super().__call__(task, system, messages, **kw)

    holder["llm"] = Spy()
    client.post("/api/sat/practice/explain", json={"question_id": "q1", "answer": "A"})
    assert "terse" in seen[0]


def test_a_wrong_answer_can_be_tagged_with_a_reason_and_shows_in_the_summary(env):
    client, services, _ = env
    services.bank.add_many([question()])
    wrong = client.post("/api/sat/practice/answer", json={"question_id": "q1", "answer": "A"}).json()
    assert wrong["attempt_id"]
    ok = client.post("/api/sat/practice/mistake", json={"attempt_id": wrong["attempt_id"], "reason": "misread"})
    assert ok.status_code == 200
    summary = client.get("/api/sat/mistakes").json()
    assert summary["by_reason"] == {"misread": 1} and summary["reasons"]["misread"]
    assert client.post("/api/sat/practice/mistake", json={"attempt_id": wrong["attempt_id"], "reason": "x"}).status_code == 422
    assert client.post("/api/sat/practice/mistake", json={"attempt_id": "nope", "reason": "guess"}).status_code == 404


def _answer_n(client, qid, answers):
    for a in answers:
        client.post("/api/sat/practice/answer", json={"question_id": qid, "answer": a})


# ---- follow-up chat about an explanation ------------------------------------

class Spy(FakeLLM):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.calls = []

    async def __call__(self, task, system, messages, **kw):
        self.calls.append((task, system, messages, kw))
        return await super().__call__(task, system, messages, **kw)


def test_chat_answers_a_follow_up_with_the_question_and_explanation_in_view(env):
    client, services, holder = env
    services.bank.add_many([question()])
    holder["llm"] = spy = Spy(text="Because you subtract 1 from both sides: $x=1$.")
    r = client.post("/api/sat/practice/chat", json={
        "question_id": "q1", "answer": "A", "explanation": "Subtract 1 from both sides.",
        "history": [{"role": "user", "content": "why?"}, {"role": "assistant", "content": "Because."}],
        "message": "Why subtract and not add?",
    })
    assert r.status_code == 200 and "subtract 1" in r.json()["text"]
    task, system, messages, _ = spy.calls[0]
    assert task.value == "tutor_chat"
    prompt = messages[-1]["content"]
    for needle in ("Solve $x+1=2$.", "Subtract 1 from both sides.", "why?", "Because.", "Why subtract and not add?"):
        assert needle in prompt
    assert "wrote the explanation" in system


def test_chat_uses_the_chosen_tutor_style(env):
    client, services, holder = env
    services.bank.add_many([question()])
    client.post("/api/sat/profile", json={"tutor_style": "strict"})
    holder["llm"] = spy = Spy()
    client.post("/api/sat/practice/chat", json={"question_id": "q1", "answer": "A", "explanation": "e", "message": "huh?"})
    assert "terse" in spy.calls[0][1].lower()


def test_chat_rejects_empty_unknown_and_oversized_input(env):
    client, services, _ = env
    services.bank.add_many([question()])
    base = {"question_id": "q1", "answer": "A", "explanation": "e"}
    assert client.post("/api/sat/practice/chat", json={**base, "message": "   "}).status_code == 422
    assert client.post("/api/sat/practice/chat", json={**base, "message": "x" * 2001}).status_code == 422
    assert client.post("/api/sat/practice/chat", json={**base, "message": "hi", "history": [{"role": "system", "content": "x"}]}).status_code == 422
    assert client.post("/api/sat/practice/chat", json={**base, "question_id": "nope", "message": "hi"}).status_code == 404


def test_chat_reports_claude_being_unavailable(env):
    client, services, holder = env
    services.bank.add_many([question()])
    holder["llm"] = FakeLLM(exc=ClaudeUnavailable("usage_limit", "Limit reached"))
    r = client.post("/api/sat/practice/chat", json={"question_id": "q1", "answer": "A", "explanation": "e", "message": "hi"})
    assert r.status_code == 503 and r.json()["detail"]["code"] == "usage_limit"


# ---- answer rows cut from a question picture ---------------------------------

def _split_picture():
    from tests.sat.test_splitimg import picture, png

    return png(picture()[0])


def _image_question(qid="img1"):
    q = question(qid)
    q.question_image = True
    q.choices = [Choice(label=c, text_latex="") for c in "ABCD"]
    return q











# ---- mastery roadmap, quizzes and hard-weighted practice ---------------------

def q(qid, skill, difficulty="medium"):
    item = question(qid, skill)
    item.difficulty = difficulty
    return item


def test_mastery_returns_the_track_in_order_with_items_current_area_and_percent(env):
    client, services, _ = env
    data = client.get("/api/sat/mastery", params={"track": "finance"}).json()
    assert data["track"] == "finance" and data["current"] == "finance-essentials" and data["course_percent"] == 0
    assert [d["id"] for d in data["domains"]] == ["finance-essentials"]
    alg = data["domains"][0]
    assert alg["status"] == "new" and alg["current_skill"] == "fi"
    assert [i["kind"] for i in alg["items"]] == ["skill"] * 3 + ["checkpoint"] + ["skill"] * 2 + ["test"]
    assert [d["id"] for d in client.get("/api/sat/mastery", params={"track": "core"}).json()["domains"]] == ["business-foundations"]
    assert [d["id"] for d in client.get("/api/sat/mastery").json()["domains"]] == ["finance-essentials", "business-foundations"]
    assert client.get("/api/sat/mastery", params={"track": "science"}).status_code == 422


def test_practice_works_on_the_current_skill_of_the_current_area(env):
    client, services, _ = env
    services.bank.add_many([q("a1", "fi"), q("a2", "fm"), q("g1", "pd")])
    for _ in range(10):
        assert client.post("/api/sat/practice/next", json={"track": "finance"}).json()["id"] == "a1"
    _answer_n(client, "a1", ["B"] * 5)                     # the first skill is now done
    mastery = client.get("/api/sat/mastery", params={"track": "finance"}).json()["domains"][0]
    assert mastery["current_skill"] == "fm"
    assert client.post("/api/sat/practice/next", json={"track": "finance"}).json()["id"] == "a2"


def test_choosing_an_area_on_the_roadmap_overrides_the_current_one(env):
    client, services, _ = env
    services.bank.add_many([q("a1", "fi"), q("g1", "pd")])
    got = client.post("/api/sat/practice/next", json={"track": "finance", "domain_id": "business-foundations"}).json()
    assert got["id"] == "g1"


def test_a_track_never_serves_the_other_section_and_an_empty_one_reports_bank_empty(env):
    client, services, _ = env
    services.bank.add_many([q("m1", "fm"), q("w1", "co")])
    for _ in range(5):
        assert client.post("/api/sat/practice/next", json={"track": "finance"}).json()["id"] == "m1"
        assert client.post("/api/sat/practice/next", json={"track": "core"}).json()["id"] == "w1"
    services.bank.add_many([q("only-math", "fi")])
    empty = env[1].bank  # noqa: F841
    r = client.post("/api/sat/practice/next", json={"track": "core", "exclude": ["w1"]})
    assert r.status_code == 200 and r.json()["id"] == "w1"       # recycled rather than leaking a math question


def test_questions_carry_their_topic_and_area_names(env):
    client, services, _ = env
    services.bank.add_many([q("a1", "fm")])
    nxt = client.post("/api/sat/practice/next", json={}).json()
    assert nxt["skill_name"] == "Financial-Information Management" and nxt["domain_name"] == "Finance Essentials"


def test_practice_leans_hard(env):
    client, services, _ = env
    services.bank.add_many([q("h", "fm", "hard"), q("e", "fm", "easy"), q("m", "fm", "medium")])
    hard = sum(client.post("/api/sat/practice/next", json={"skill_ids": ["fm"]}).json()["id"] == "h" for _ in range(300))
    assert hard >= 120      # at least ~40% hard where a flat pick would give a third


def _bank_for_quiz(services, skill="fi", hard=8, medium=4, easy=4):
    tag = skill[:3] + skill[-3:]
    items = ([q(f"h{i}-{tag}", skill, "hard") for i in range(hard)] + [q(f"m{i}-{tag}", skill, "medium") for i in range(medium)]
             + [q(f"e{i}-{tag}", skill, "easy") for i in range(easy)])
    services.bank.add_many(items)


def test_checkpoint_quiz_is_five_hard_leaning_questions_without_answers(env):
    client, services, _ = env
    for sk in ("fi", "fm", "rm"):
        _bank_for_quiz(services, sk) if sk == "fm" else services.bank.add_many([q(f"{sk}{i}", sk, "hard") for i in range(3)])
    r = client.post("/api/sat/quiz/start", json={"quiz_id": "finance-essentials:cp1"}).json()
    assert r["n"] == 5 and r["pass_needed"] == 4 and len(r["questions"]) == 5 and "checkpoint" in r["title"]
    assert all("key" not in x for x in r["questions"])
    assert client.post("/api/sat/quiz/start", json={"quiz_id": "finance-essentials:cp9"}).status_code == 404


def test_area_test_is_ten_questions_seven_hard_when_the_bank_has_them(env):
    client, services, _ = env
    for sk in ["fi", "fm"]:
        _bank_for_quiz(services, sk, hard=6, medium=3, easy=3)
    r = client.post("/api/sat/quiz/start", json={"quiz_id": "finance-essentials:test"}).json()
    ids = [x["id"] for x in r["questions"]]
    assert len(ids) == 10 and len(set(ids)) == 10 and sum(i.startswith("h") for i in ids) >= 7


def test_a_quiz_with_a_thin_bank_still_runs_with_what_exists_and_scales_the_pass_mark(env):
    client, services, _ = env
    services.bank.add_many([q(f"x{i}", "fm", "hard") for i in range(5)])
    r = client.post("/api/sat/quiz/start", json={"quiz_id": "finance-essentials:test"}).json()
    assert r["n"] == 5 and r["pass_needed"] == 4      # 8 of 10 scaled to 5 questions


def test_a_quiz_with_no_questions_is_bank_empty(env):
    client, *_ = env
    r = client.post("/api/sat/quiz/start", json={"quiz_id": "finance-essentials:test"})
    assert r.status_code == 404 and r.json()["detail"]["code"] == "bank_empty"


def test_submitting_a_passing_quiz_records_attempts_masters_the_area_and_moves_on(env):
    client, services, _ = env
    for sk in ["fi", "fm"]:
        _bank_for_quiz(services, sk, hard=6, medium=3, easy=3)
    start = client.post("/api/sat/quiz/start", json={"quiz_id": "finance-essentials:test"}).json()
    answers = [{"question_id": x["id"], "answer": "B"} for x in start["questions"]]          # B is the key
    done = client.post("/api/sat/quiz/submit", json={"quiz_id": "finance-essentials:test", "answers": answers}).json()
    assert (done["correct"], done["n"], done["passed"], done["needed"]) == (10, 10, True, 8)
    assert all(r["correct"] and r["correct_answer"] == "B" for r in done["results"])
    assert len([a for a in services.attempts.all() if a.source == "quiz"]) == 10
    after = client.get("/api/sat/mastery", params={"track": "mixed"}).json()
    assert after["domains"][0]["status"] == "mastered" and after["current"] == "business-foundations" and after["course_percent"] > 0


def test_a_failed_quiz_does_not_master_and_a_retry_can_still_pass(env):
    client, services, _ = env
    _bank_for_quiz(services, "fm", hard=6, medium=3, easy=3)
    start = client.post("/api/sat/quiz/start", json={"quiz_id": "finance-essentials:test"}).json()
    bad = [{"question_id": x["id"], "answer": "A"} for x in start["questions"]]
    done = client.post("/api/sat/quiz/submit", json={"quiz_id": "finance-essentials:test", "answers": bad}).json()
    assert done["passed"] is False and done["correct"] == 0
    assert client.get("/api/sat/mastery", params={"track": "finance"}).json()["domains"][0]["status"] != "mastered"
    good = [{"question_id": x["id"], "answer": "B"} for x in start["questions"]]
    assert client.post("/api/sat/quiz/submit", json={"quiz_id": "finance-essentials:test", "answers": good}).json()["passed"] is True


def test_quiz_submit_rejects_bad_input(env):
    client, services, _ = env
    services.bank.add_many([q("x", "fm")])
    assert client.post("/api/sat/quiz/submit", json={"quiz_id": "finance-essentials:test", "answers": []}).status_code == 422
    assert client.post("/api/sat/quiz/submit", json={"quiz_id": "nope:test", "answers": [{"question_id": "x", "answer": "B"}]}).status_code == 404
    assert client.post("/api/sat/quiz/submit", json={"quiz_id": "finance-essentials:test", "answers": [{"question_id": "ghost", "answer": "B"}]}).status_code == 404


def test_skipping_an_area_moves_the_roadmap_on_and_resuming_brings_it_back(env):
    client, *_ = env
    assert client.get("/api/sat/mastery", params={"track": "mixed"}).json()["current"] == "finance-essentials"
    client.post("/api/sat/mastery/skip", json={"domain_id": "finance-essentials"})
    after = client.get("/api/sat/mastery", params={"track": "mixed"}).json()
    assert after["current"] == "business-foundations" and after["domains"][0]["status"] == "skipped"
    client.post("/api/sat/mastery/unskip", json={"domain_id": "finance-essentials"})
    assert client.get("/api/sat/mastery", params={"track": "mixed"}).json()["current"] == "finance-essentials"
    assert client.post("/api/sat/mastery/skip", json={"domain_id": "nope"}).status_code == 404


# ---- timed mock exam ----------------------------------------------------------

def _bank_mix(services, fi=6, pd=2):
    services.bank.add_many([q(f"f{i}", "fi") for i in range(fi)] + [q(f"p{i}", "pd") for i in range(pd)])


def test_mock_start_draws_an_area_weighted_exam_without_answers(env):
    client, services, _ = env
    _bank_mix(services)
    r = client.post("/api/sat/exam/mock/start", json={"n": 4}).json()
    ids = [x["id"] for x in r["questions"]]
    assert r["n"] == 4 and len(set(ids)) == 4 and r["minutes"] == 90
    assert sum(i.startswith("f") for i in ids) == 3 and sum(i.startswith("p") for i in ids) == 1
    assert all("key" not in x for x in r["questions"])


def test_mock_start_uses_the_whole_bank_when_it_is_smaller_than_the_exam(env):
    client, services, _ = env
    _bank_mix(services)
    r = client.post("/api/sat/exam/mock/start", json={}).json()
    assert r["n"] == 8
    assert client.post("/api/sat/exam/mock/start", json={"minutes": 3}).status_code == 422


def test_mock_start_on_an_empty_bank_says_so(env):
    client, *_ = env
    r = client.post("/api/sat/exam/mock/start", json={})
    assert r.status_code == 404 and r.json()["detail"]["code"] == "bank_empty"


def test_mock_submit_scores_by_area_counts_blanks_as_wrong_and_is_remembered(env):
    client, services, _ = env
    _bank_mix(services, fi=2, pd=2)         # every question's key is B
    answers = [
        {"question_id": "f0", "answer": "B", "time_seconds": 10},      # right
        {"question_id": "f1", "answer": "A"},                          # wrong
        {"question_id": "p0", "answer": None},                         # left blank
        {"question_id": "p1", "answer": "B"},                          # right
    ]
    r = client.post("/api/sat/exam/mock/submit", json={"answers": answers, "seconds_used": 1234}).json()
    assert (r["correct"], r["n"], r["percent"], r["seconds_used"]) == (2, 4, 50, 1234)
    by = {a["skill_id"]: (a["correct"], a["n"]) for a in r["by_area"]}
    assert by == {"fi": (1, 2), "pd": (1, 2)} and r["by_area"][0]["name"]
    assert {m["question_id"]: m["student_answer"] for m in r["misses"]} == {"f1": "A", "p0": None}
    assert all(m["correct_answer"] == "B" for m in r["misses"])
    # only answered questions become practice history, tagged as a mock exam
    mock = [a for a in services.attempts.all() if a.source == "mock"]
    assert sorted(a.question_ref for a in mock) == ["f0", "f1", "p1"]
    hist = client.get("/api/sat/exam/mock/history").json()["exams"]
    assert len(hist) == 1 and hist[0]["correct"] == 2 and hist[0]["n"] == 4


def test_mock_submit_rejects_bad_input(env):
    client, services, _ = env
    _bank_mix(services)
    assert client.post("/api/sat/exam/mock/submit", json={"answers": [], "seconds_used": 5}).status_code == 422
    assert client.post("/api/sat/exam/mock/submit", json={"answers": [{"question_id": "ghost", "answer": "A"}], "seconds_used": 5}).status_code == 404
    assert client.post("/api/sat/exam/mock/submit", json={"answers": [{"question_id": "f0", "answer": "A"}], "seconds_used": -1}).status_code == 422
def test_dont_know_counts_as_a_miss_and_still_gets_an_explanation_and_chat(env):
    client, services, holder = env
    services.bank.add_many([question()])
    done = client.post("/api/sat/practice/answer", json={"question_id": "q1", "answer": "IDK", "time_seconds": 4}).json()
    assert done["correct"] is False and done["correct_answer"] == "B" and done["attempt_id"]
    assert [a.correct for a in services.attempts.all()] == [False]
    holder["llm"] = spy = Spy(text="It is B.")
    assert client.post("/api/sat/practice/explain", json={"question_id": "q1", "answer": "IDK"}).status_code == 200
    assert "did not know" in spy.calls[0][2][-1]["content"]
    chat = client.post("/api/sat/practice/chat", json={"question_id": "q1", "answer": "IDK", "explanation": "e", "message": "why B?"})
    assert chat.status_code == 200 and "did not know" in spy.calls[1][2][-1]["content"]


# ---- team decision making case coach -------------------------------------------

_CASE = {"title": "T", "scenario": "S", "issues": ["i"], "tasks": ["t"], "areas": ["fi"]}
_REVIEW = {"scores": [{"criterion": "c", "score": 4, "comment": "ok"}], "strengths": ["s"], "improvements": ["i"], "outline": "o"}


def test_case_new_returns_a_case_and_review_returns_feedback(env):
    client, _, holder = env
    holder["llm"] = FakeLLM(text=json.dumps(_CASE))
    made = client.post("/api/sat/case/new", json={"focus": "banking"})
    assert made.status_code == 200 and made.json()["title"] == "T"
    holder["llm"] = FakeLLM(text=json.dumps(_REVIEW))
    got = client.post("/api/sat/case/review", json={"case": made.json(), "response": "My recommendation is to do X because Y."})
    assert got.status_code == 200 and got.json()["scores"][0]["score"] == 4


def test_case_review_rejects_an_empty_or_huge_response(env):
    client, _, holder = env
    holder["llm"] = FakeLLM(text=json.dumps(_REVIEW))
    assert client.post("/api/sat/case/review", json={"case": _CASE, "response": "  "}).status_code == 422
    assert client.post("/api/sat/case/review", json={"case": _CASE, "response": "x" * 9001}).status_code == 422


def test_case_endpoints_explain_a_bad_model_reply_and_an_unavailable_claude(env):
    client, _, holder = env
    holder["llm"] = FakeLLM(text="nope")
    r = client.post("/api/sat/case/new", json={})
    assert r.status_code == 502 and r.json()["detail"]["code"] == "case_parse_failed"
    holder["llm"] = FakeLLM(exc=ClaudeUnavailable("usage_limit", "Limit reached"))
    assert client.post("/api/sat/case/new", json={}).status_code == 503


# ---- the tutor writes more questions ---------------------------------------------------------------------

def _generated_item(stem="A firm has current assets of $90,000 and current liabilities of $40,000. What is its current ratio?"):
    return {
        "stem_latex": stem, "difficulty": "medium", "indicator": "FI: Explain liquidity ratios",
        "choices": [{"label": "A", "text_latex": "1.5"}, {"label": "B", "text_latex": "2.25"}, {"label": "C", "text_latex": "0.44"}, {"label": "D", "text_latex": "3.00"}],
        "key": "B", "rationale_text": "Current ratio = $90,000 ÷ $40,000 = 2.25.",
    }


def test_making_more_questions_adds_them_to_the_bank_and_marks_them(env):
    import json

    client, services, holder = env
    holder["llm"] = FakeLLM(json.dumps({"questions": [_generated_item()]}))
    r = client.post("/api/sat/bank/generate", json={"skill_id": "fi", "n": 3})
    assert r.status_code == 200 and r.json()["added"] == 1 and r.json()["problems"] == []
    qid = r.json()["ids"][0]
    assert services.bank.get(qid).generated is True
    nxt = client.post("/api/sat/practice/next", json={"skill_ids": ["fi"]}).json()
    assert nxt["generated"] is True and "key" not in nxt


def test_making_questions_reports_a_bad_reply_and_an_unknown_area(env):
    client, services, holder = env
    holder["llm"] = FakeLLM("sorry, no")
    assert client.post("/api/sat/bank/generate", json={"skill_id": "fi", "n": 3}).status_code == 502
    assert client.post("/api/sat/bank/generate", json={"skill_id": "nope", "n": 3}).status_code == 422


def test_a_student_can_remove_a_bad_ai_question_but_never_an_official_one(env):
    import json

    client, services, holder = env
    holder["llm"] = FakeLLM(json.dumps({"questions": [_generated_item()]}))
    gen = client.post("/api/sat/bank/generate", json={"skill_id": "fi", "n": 1}).json()["ids"][0]
    services.bank.add_many([question("official")])
    assert client.post(f"/api/sat/bank/question/{gen}/remove").json() == {"removed": True}
    assert services.bank.get(gen) is None
    assert client.post("/api/sat/bank/question/official/remove").status_code == 409
    assert services.bank.get("official") is not None


# ---- helper model settings ----------------------------------------------------------------------------------

def test_the_helper_key_is_saved_but_never_sent_back(env):
    client, services, _ = env
    body = {"per_task": {}, "pin_all": None, "auth_mode": "claude_code", "helper": {"base_url": "https://x.example/v1", "model": "m", "api_key": "sk-very-secret-1234"}}
    put = client.put("/api/sat/settings/routing", json=body).json()
    assert put["helper"]["api_key"] == "" and put["helper"]["api_key_set"] is True
    got = client.get("/api/sat/settings/routing").json()
    assert "sk-very-secret-1234" not in json.dumps(got) and got["helper"]["api_key_set"] is True
    assert sat_llm.load_routing().helper.api_key == "sk-very-secret-1234"
    # saving again with the key box left empty keeps the saved key
    again = {**body, "helper": {"base_url": "https://x.example/v1", "model": "m2", "api_key": ""}}
    client.put("/api/sat/settings/routing", json=again)
    assert sat_llm.load_routing().helper.api_key == "sk-very-secret-1234" and sat_llm.load_routing().helper.model == "m2"


def test_removing_the_helper_forgets_the_key(env):
    client, services, _ = env
    client.put("/api/sat/settings/routing", json={"per_task": {}, "pin_all": None, "auth_mode": "claude_code", "helper": {"base_url": "https://x/v1", "model": "m", "api_key": "sk-abcdefghij"}})
    client.put("/api/sat/settings/routing", json={"per_task": {}, "pin_all": None, "auth_mode": "claude_code", "helper": None})
    assert sat_llm.load_routing().helper is None


def test_the_presets_are_listed_and_the_helper_can_be_tested(env, monkeypatch):
    client, services, _ = env
    assert {"ollama", "gemini", "nvidia"} <= {p["id"] for p in client.get("/api/sat/settings/helper/presets").json()["presets"]}
    from learndeca.sat import helper as helper_mod
    from learndeca.sat.llm import Completion

    async def fine(helper, system, messages, **kw):
        return Completion(text="OK", model="gemma3", input_tokens=5, output_tokens=1)

    monkeypatch.setattr(helper_mod, "call_helper", fine)
    got = client.post("/api/sat/settings/helper/test", json={"base_url": "http://localhost:11434/v1", "model": "gemma3"}).json()
    assert got == {"ok": True, "model": "gemma3"}

    async def broken(helper, system, messages, **kw):
        raise helper_mod.HelperError("The helper model could not be reached.")

    monkeypatch.setattr(helper_mod, "call_helper", broken)
    r = client.post("/api/sat/settings/helper/test", json={"base_url": "http://localhost:1/v1", "model": "m"})
    assert r.status_code == 502 and "could not be reached" in r.json()["detail"]["hint"]


def test_plan_status_says_when_the_plan_ran_out(env):
    from learndeca.sat import fallback

    client, services, _ = env
    fallback.clear()
    assert client.get("/api/sat/plan-status").json()["limit_active"] is False
    fallback.mark_limit()
    got = client.get("/api/sat/plan-status").json()
    fallback.clear()
    assert got["limit_active"] is True and got["seconds_left"] > 0 and got["helper_set"] is False


def test_review_queue_serves_missed_questions_until_they_are_right(env):
    client, services, _ = env
    services.bank.add_many([question("a"), question("b")])
    assert client.get("/api/sat/review/summary").json() == {"open": 0}
    assert client.post("/api/sat/review/next", json={"exclude": []}).status_code == 404
    wrong = "A" if services.bank.get("a").key != "A" else "B"
    client.post("/api/sat/practice/answer", json={"question_id": "a", "answer": wrong})
    assert client.get("/api/sat/review/summary").json() == {"open": 1}
    nxt = client.post("/api/sat/review/next", json={"exclude": []}).json()
    assert nxt["id"] == "a" and "key" not in nxt
    assert client.post("/api/sat/review/next", json={"exclude": ["a"]}).status_code == 404
    client.post("/api/sat/practice/answer", json={"question_id": "a", "answer": services.bank.get("a").key})
    assert client.get("/api/sat/review/summary").json() == {"open": 0}


def test_the_bank_can_be_browsed_without_revealing_answers(env):
    client, services, _ = env
    services.bank.add_many([question("a"), question("b")])
    got = client.get("/api/sat/bank/browse", params={"limit": 1}).json()
    assert got["total"] == 2 and len(got["items"]) == 1 and "key" not in got["items"][0]
    assert client.get("/api/sat/bank/browse", params={"source": "ai"}).json()["total"] == 0
    assert client.get("/api/sat/bank/browse", params={"source": "nonsense"}).status_code == 422


def test_areas_are_listed_with_counts_and_only_areas_from_your_questions_can_be_renamed(env):
    from learndeca.sat.pack import register_area

    client, services, _ = env
    register_area("pr")
    got = {a["id"]: a for a in client.get("/api/sat/areas").json()["areas"]}
    assert got["pr"]["renamable"] is True and got["fi"]["renamable"] is False and got["pr"]["questions"] == 0
    assert client.post("/api/sat/areas/pr/name", json={"name": "Promotion"}).status_code == 200
    assert {a["id"]: a["name"] for a in client.get("/api/sat/areas").json()["areas"]}["pr"] == "Promotion"
    assert client.post("/api/sat/areas/fi/name", json={"name": "Hacked"}).status_code == 404


def test_the_cluster_is_saved_and_shapes_what_the_tutor_is_told(env):
    from learndeca.sat.scope import deca_scope

    client, *_ = env
    assert client.get("/api/sat/profile").json()["cluster"] == "Finance"
    got = client.post("/api/sat/profile", json={"cluster": "Marketing"}).json()
    assert got["cluster"] == "Marketing" and "Marketing" in got["clusters"]
    assert "preparing for the Marketing career cluster" in deca_scope()
