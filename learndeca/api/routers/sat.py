"""HTTP surface for DECA Tutor. Thin glue over learndeca.sat; no study logic lives here."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
import asyncio
import random
import shutil
import tempfile
import time
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel, Field, field_validator

from learndeca.sat import llm as sat_llm
from learndeca.sat import profile as sat_profile
from learndeca.sat.attempts import Attempt
from learndeca.sat.bank import BankQuestion
from learndeca.sat.bankimport import parse_bank_pdf
from learndeca.sat.bankjobs import ImportJob, ImportJobs
from learndeca.sat.deca_exam import is_deca_exam
from learndeca.sat.claude_status import check_claude_code
from learndeca.sat.subscriptions import check_subscription
from learndeca.sat.diagnostic import build_diagnostic
from learndeca.sat.grading import grade
from learndeca.sat.generate import GenerateError, generate_questions
from learndeca.sat.case import CaseError, CaseStudy, generate_case, review_case
from learndeca.sat.mock import allocate
from learndeca.sat.mastery import SKILL_NEEDED, SKILL_WINDOW, compute_roadmap, course_percent, current_area, quiz_spec, track_domains
from learndeca.sat.quiz import build_quiz, pass_mark
from learndeca.sat.mistakes import REASONS
from learndeca.sat.style import STYLES
from learndeca.sat.llm import ClaudeUnavailable, OpusNotConfirmed, Routing
from learndeca.sat.pack import EXAM_PACK
from learndeca.sat.services import SatServices, build_services
from learndeca.sat.skillmap import compute_skill_map, weakest

router = APIRouter(tags=["sat"])
MAX_PDF_BYTES = 1024 * 1024 * 1024  # question books run to hundreds of MB; streamed to disk, never held in memory
MAX_IMAGE_BYTES = 5 * 1024 * 1024
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


@lru_cache(maxsize=1)
def _default_services() -> SatServices:
    return build_services()


def get_services() -> SatServices:
    return _default_services()


Services = Depends(get_services)


def _error(status: int, code: str, hint: str) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "hint": hint})


def _model_errors(exc: Exception) -> HTTPException:
    if isinstance(exc, ClaudeUnavailable):
        return _error(503, exc.reason, exc.hint)
    if isinstance(exc, OpusNotConfirmed):
        return _error(409, "opus_confirmation_required", "This uses Claude Opus. Confirm to continue.")
    raise exc


class PublicQuestion(BaseModel):
    id: str
    skill_id: str
    kind: str
    difficulty: str | None
    stem_latex: str
    passage_latex: str | None = None
    section: str = "finance"
    #: True when the question is a picture (equations and figures); fetch it from ``/bank/image/{id}/question``.
    image: bool = False
    skill_name: str = ""
    domain_name: str = ""
    #: Written by the tutor, not taken from the exam: the app labels these.
    generated: bool = False
    choices: list[dict] | None


def _domain_name(skill_id: str) -> str:
    domain_id = EXAM_PACK.skill(skill_id).domain_id
    return next(d.name for d in EXAM_PACK.domains if d.id == domain_id)


def _section(skill_id: str) -> str:
    domain_id = EXAM_PACK.skill(skill_id).domain_id
    return next(d.section for d in EXAM_PACK.domains if d.id == domain_id)


def _public(q: BankQuestion, services: SatServices) -> PublicQuestion:
    return PublicQuestion(
        id=q.id, skill_id=q.skill_id, kind=q.kind, difficulty=q.difficulty, stem_latex=q.stem_latex,
        passage_latex=q.passage_latex,
        section=_section(q.skill_id),
        image=q.question_image,
        skill_name=EXAM_PACK.skill(q.skill_id).name,
        domain_name=_domain_name(q.skill_id),
        generated=q.generated,
        choices=[c.model_dump() for c in q.choices] if q.choices else None,
    )


# ---- profile ---------------------------------------------------------------

class ProfileUpdate(BaseModel):
    onboarded: bool | None = None
    source: str | None = None
    auth_mode: Literal["claude_code", "api_key", "chatgpt_cli", "grok_cli"] | None = None
    tutor_style: str | None = None
    cluster: str | None = Field(default=None, max_length=60)

    @field_validator("tutor_style")
    @classmethod
    def _known_style(cls, v):
        if v is not None and v not in STYLES:
            raise ValueError("unknown tutor style")
        return v


def _profile_payload() -> dict:
    p, routing, status = sat_profile.load_profile(), sat_llm.load_routing(), check_claude_code()
    return {
        "onboarded": p.onboarded, "source": p.source, "auth_mode": routing.auth_mode,
        "tutor_style": p.tutor_style, "cluster": sat_profile.cluster_name(), "clusters": list(sat_profile.CLUSTERS),
        "styles": {k: {"label": v["label"], "blurb": v["blurb"]} for k, v in STYLES.items()},
        "claude": {"installed": status.installed, "logged_in": status.logged_in, "detail": status.detail},
        "subscriptions": {mode: vars(check_subscription(mode)) for mode in ("chatgpt_cli", "grok_cli")},
    }


@router.get("/profile")
async def get_profile():
    return _profile_payload()


@router.post("/profile")
async def set_profile(body: ProfileUpdate):
    p = sat_profile.load_profile()
    if body.onboarded is not None:
        p.onboarded = body.onboarded
    if body.source is not None:
        p.source = body.source
    if body.tutor_style is not None:
        p.tutor_style = body.tutor_style
    if body.cluster is not None and " ".join(body.cluster.split()):
        p.cluster = " ".join(body.cluster.split())[:60]
    sat_profile.save_profile(p)
    if body.auth_mode is not None:
        routing = sat_llm.load_routing()
        routing.auth_mode = body.auth_mode
        sat_llm.save_routing(routing)
    return _profile_payload()


# ---- bank ------------------------------------------------------------------

@router.post("/bank/import/preview")
async def bank_import_preview(
    file: UploadFile = File(...),
    confirmed_opus: bool = False,
    first_page: int | None = None,
    last_page: int | None = None,
    services: SatServices = Services,
):
    if (first_page is not None and first_page < 1) or (
        first_page and last_page and last_page < first_page
    ):
        raise _error(422, "bad_page_range", "Page numbers start at 1 and the last page can't come before the first.")
    with tempfile.TemporaryDirectory(prefix="sat-bank-") as tmp:
        path = Path(tmp) / Path(file.filename or "bank.pdf").name
        size = 0
        with path.open("wb") as out:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_PDF_BYTES:
                    raise _error(413, "file_too_large", "PDFs up to 1 GB are supported.")
                out.write(chunk)
        try:
            preview = await parse_bank_pdf(
                path, services.llm, confirmed_opus=confirmed_opus, db_path=services.db_path,
                first_page=first_page, last_page=last_page,
            )
        except (ClaudeUnavailable, OpusNotConfirmed) as exc:
            raise _model_errors(exc) from exc
    return {
        "questions": [q.model_dump() for q in preview.questions],
        "problems": preview.problems,
        "pages_via_vision": preview.pages_via_vision,
    }


IMPORT_JOBS = ImportJobs()


def _job_view(job: ImportJob) -> dict:
    done = job.state == "done"
    return {
        "state": job.state, "done": job.done, "total": job.total, "filename": job.filename,
        "found": job.found, "problems": job.preview.problems, "error": job.error,
        "added": job.added,
        "questions": [q.model_dump() for q in job.preview.questions] if done and job.added is None else None,
    }


@router.post("/bank/import/start")
async def bank_import_start(
    file: UploadFile = File(...), confirmed_opus: bool = False, services: SatServices = Services
):
    """Read a whole PDF in the background. Poll ``/bank/import/jobs/{id}`` for progress."""
    tmp = Path(tempfile.mkdtemp(prefix="sat-bank-"))
    name = Path(file.filename or "bank.pdf").name
    path = tmp / name
    try:
        size = 0
        with path.open("wb") as out:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_PDF_BYTES:
                    raise _error(413, "file_too_large", "PDFs up to 1 GB are supported.")
                out.write(chunk)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    # DECA sample exams are read in code (no model, nothing to confirm); anything else needs Opus.
    is_exam = await asyncio.to_thread(is_deca_exam, path)
    if not is_exam and not confirmed_opus:
        shutil.rmtree(tmp, ignore_errors=True)
        raise _model_errors(OpusNotConfirmed())
    job = IMPORT_JOBS.start(
        path, services.llm, confirmed_opus=confirmed_opus, db_path=services.db_path, filename=name, cleanup=tmp,
        exam_store=services.bank if is_exam else None,
    )
    return {"job_id": job.id}


def _require_job(job_id: str) -> ImportJob:
    try:
        return IMPORT_JOBS.get(job_id)
    except KeyError:
        raise _error(404, "job_not_found", "That import is no longer running. Start it again.") from None


@router.get("/bank/import/jobs/{job_id}")
async def bank_import_status(job_id: str):
    return _job_view(_require_job(job_id))


@router.post("/bank/import/jobs/{job_id}/cancel")
async def bank_import_cancel(job_id: str):
    _require_job(job_id)
    IMPORT_JOBS.cancel(job_id)
    return _job_view(IMPORT_JOBS.get(job_id))


class CommitQuestions(BaseModel):
    questions: list[BankQuestion]


@router.post("/bank/import/commit")
async def bank_import_commit(body: CommitQuestions, services: SatServices = Services):
    try:
        return {"inserted": services.bank.add_many(body.questions)}
    except ValueError as exc:
        raise _error(422, "invalid_question", str(exc)) from exc


@router.get("/bank/image/{question_id}/{kind}")
async def bank_image(question_id: str, kind: Literal["question", "rationale"], services: SatServices = Services):
    png = services.bank.get_image(question_id, kind)
    if png is None:
        raise _error(404, "image_not_found", "That picture is not in the bank.")
    return Response(content=png, media_type="image/png", headers={"Cache-Control": "private, max-age=86400"})


@router.get("/bank/counts")
async def bank_counts(services: SatServices = Services):
    return services.bank.counts_by_skill()


# ---- skill map, diagnostic, practice ---------------------------------------

def _skill_map(services: SatServices):
    return compute_skill_map(services.attempts.all(), EXAM_PACK, time.time())


@router.get("/skillmap")
async def skillmap(services: SatServices = Services):
    states = _skill_map(services)
    domains = {d.id: d.name for d in EXAM_PACK.domains}
    return {
        "skills": [
            {"id": s.id, "name": s.name, "domain": domains[s.domain_id], "accuracy": states[s.id].accuracy,
             "confidence": states[s.id].confidence, "n": states[s.id].n}
            for s in EXAM_PACK.skills()
        ]
    }


@router.post("/diagnostic")
async def diagnostic(services: SatServices = Services):
    diag = build_diagnostic(services.bank, EXAM_PACK, _skill_map(services), n=24)
    return {"questions": [_public(q, services).model_dump() for q in diag.questions], "missing_skills": diag.missing_skills}


Track = Literal["finance", "core", "mixed"]


def _roadmap(services: SatServices):
    return compute_roadmap(services.attempts.all(), EXAM_PACK, services.mastery.skipped(), services.mastery.passed())


def _track_skills(track: str | None) -> list[str]:
    return [s.id for d in track_domains(EXAM_PACK, track or "mixed") for s in d.skills]


@router.get("/mastery")
async def mastery(track: Track = Query(default="mixed"), services: SatServices = Services):
    order = track_domains(EXAM_PACK, track)
    areas = {a.domain_id: a for a in _roadmap(services)}
    rows = [areas[d.id] for d in order]
    current = current_area(rows, order)
    return {
        "track": track,
        "current": current.domain_id if current else None,
        "course_percent": course_percent(rows, order),
        "skill_needed": SKILL_NEEDED,
        "skill_window": SKILL_WINDOW,
        "domains": [
            {
                "id": a.domain_id, "name": a.name, "section": a.section, "status": a.status,
                "current_skill": a.current_skill,
                "items": [
                    {"kind": i.kind, "id": i.id, "name": i.name, "status": i.status,
                     "recent_correct": i.recent_correct, "recent_n": i.recent_n, "quiz_id": i.quiz_id}
                    for i in a.items
                ],
            }
            for a in rows
        ],
    }


class DomainBody(BaseModel):
    domain_id: str


def _require_domain(domain_id: str) -> None:
    if domain_id not in {d.id for d in EXAM_PACK.domains}:
        raise _error(404, "domain_not_found", "That area doesn't exist.")


@router.post("/mastery/skip")
async def mastery_skip(body: DomainBody, services: SatServices = Services):
    _require_domain(body.domain_id)
    services.mastery.skip(body.domain_id)
    return {"ok": True}


@router.post("/mastery/unskip")
async def mastery_unskip(body: DomainBody, services: SatServices = Services):
    _require_domain(body.domain_id)
    services.mastery.unskip(body.domain_id)
    return {"ok": True}


class NextBody(BaseModel):
    skill_ids: list[str] = []
    exclude: list[str] = []
    domain_id: str | None = None
    track: Track | None = None


def _practice_skills(services: SatServices, body: NextBody) -> tuple[list[str], float]:
    """Skills to practice and how hard to lean: the current skill of the chosen (or current) area."""
    hard_share = 0.5
    if body.skill_ids:
        return body.skill_ids, hard_share
    areas = {a.domain_id: a for a in _roadmap(services)}
    area = areas.get(body.domain_id) if body.domain_id else None
    if area is None and body.domain_id is None:
        order = track_domains(EXAM_PACK, body.track or "mixed")
        area = current_area([areas[d.id] for d in order], order)
    if area is None:
        return [], hard_share
    skill = next((s for s in area.skills if s.skill_id == area.current_skill), None)
    if skill is not None and skill.recent_correct >= 3:
        hard_share = 0.7  # getting it: lean harder
    if area.current_skill is None:
        hard_share = 0.8  # every skill done: this is test prep
    return ([area.current_skill] if area.current_skill else [s.skill_id for s in area.skills]), hard_share


@router.post("/practice/next")
async def practice_next(body: NextBody, services: SatServices = Services):
    skills, hard_share = _practice_skills(services, body)
    in_track = sorted(_track_skills(body.track))
    skills = skills or weakest({k: v for k, v in _skill_map(services).items() if k in set(in_track)}, 5)
    answered = {a.question_ref for a in services.attempts.all() if a.question_ref}
    target = "hard" if random.random() < hard_share else random.choice(["medium", "easy"])
    levels = [target, *[d for d in ("hard", "medium", "easy") if d != target], None]  # None: any, incl. unrated

    def pick(exclude: set[str]):
        for pool in (skills, in_track):
            for level in levels:
                found = services.bank.pick(pool, exclude=exclude, n=1, difficulty=level)
                if found:
                    return found
        return []

    # Prefer questions never answered; once the bank is used up, recycle rather than report it empty.
    found = pick(set(body.exclude) | answered) or pick(set(body.exclude)) or pick(set())
    if not found:
        raise _error(404, "bank_empty", "No questions yet. Upload a question-bank PDF in the Bank tab.")
    return _public(found[0], services)


class ReviewNextBody(BaseModel):
    exclude: list[str] = []


@router.get("/review/summary")
async def review_summary(services: SatServices = Services):
    from learndeca.sat.review import open_misses

    return {"open": len(open_misses(services.attempts.all()))}


@router.post("/review/next")
async def review_next(body: ReviewNextBody, services: SatServices = Services):
    """The question the student has been missing the longest. It leaves the queue once answered right."""
    from learndeca.sat.review import open_misses

    for ref in open_misses(services.attempts.all()):
        if ref in body.exclude:
            continue
        q = services.bank.get(ref)
        if q is not None:
            return _public(q, services)
    raise _error(404, "nothing_to_review", "Nothing to review: you have no missed questions waiting.")


class QuizStartBody(BaseModel):
    quiz_id: str


@router.post("/quiz/start")
async def quiz_start(body: QuizStartBody, services: SatServices = Services):
    spec = quiz_spec(EXAM_PACK, body.quiz_id)
    if spec is None:
        raise _error(404, "quiz_not_found", "That quiz doesn't exist.")
    questions = build_quiz(services.bank, spec)
    if not questions:
        raise _error(404, "bank_empty", "There are no questions for this topic yet. Add some in the Question bank.")
    return {
        "quiz_id": spec.quiz_id, "title": spec.title, "n": len(questions),
        "pass_needed": pass_mark(spec, len(questions)),
        "questions": [_public(q, services).model_dump() for q in questions],
    }


class QuizAnswer(BaseModel):
    question_id: str
    answer: str = Field(min_length=1)
    time_seconds: float | None = None


class QuizSubmitBody(BaseModel):
    quiz_id: str
    answers: list[QuizAnswer] = Field(min_length=1, max_length=40)


@router.post("/quiz/submit")
async def quiz_submit(body: QuizSubmitBody, services: SatServices = Services):
    spec = quiz_spec(EXAM_PACK, body.quiz_id)
    if spec is None:
        raise _error(404, "quiz_not_found", "That quiz doesn't exist.")
    graded, attempts = [], []
    for a in body.answers:
        q = _require_question(services, a.question_id)
        ok = grade(q, a.answer)
        graded.append({"question_id": q.id, "correct": ok, "correct_answer": q.key})
        attempts.append(Attempt(skill_id=q.skill_id, correct=ok, occurred_at=time.time(), source="quiz",
                                question_ref=q.id, student_answer=a.answer, correct_answer=q.key,
                                time_seconds=a.time_seconds))
    services.attempts.add_many(attempts)
    right, needed = sum(g["correct"] for g in graded), pass_mark(spec, len(graded))
    passed = services.mastery.record_quiz(spec.quiz_id, correct=right, n=len(graded), needed=needed)
    return {"quiz_id": spec.quiz_id, "correct": right, "n": len(graded), "needed": needed, "passed": passed,
            "results": graded}


class AnswerBody(BaseModel):
    question_id: str
    answer: str
    time_seconds: float | None = None


def _require_question(services: SatServices, qid: str) -> BankQuestion:
    q = services.bank.get(qid)
    if q is None:
        raise _error(404, "question_not_found", "That question is no longer in the bank.")
    return q


@router.post("/practice/answer")
async def practice_answer(body: AnswerBody, services: SatServices = Services):
    q = _require_question(services, body.question_id)
    correct = grade(q, body.answer)
    attempt = Attempt(skill_id=q.skill_id, correct=correct, occurred_at=time.time(), source="practice",
                      question_ref=q.id, student_answer=body.answer, correct_answer=q.key,
                      time_seconds=body.time_seconds)
    services.attempts.add_many([attempt])
    return {
        "attempt_id": attempt.dedupe_key,
        "correct": correct, "correct_answer": q.key,
        "rationale_text": q.rationale_text, "rationale_image": q.rationale_image, "indicator": q.indicator,
    }


class MistakeBody(BaseModel):
    attempt_id: str
    reason: str

    @field_validator("reason")
    @classmethod
    def _known_reason(cls, v):
        if v not in REASONS:
            raise ValueError("unknown reason")
        return v


@router.post("/practice/mistake")
async def practice_mistake(body: MistakeBody, services: SatServices = Services):
    try:
        services.mistakes.tag(body.attempt_id, body.reason)
    except KeyError as exc:
        raise _error(404, "attempt_not_found", "That answer isn't in your history.") from exc
    return {"ok": True}


@router.get("/mistakes")
async def mistakes(services: SatServices = Services):
    return {**services.mistakes.summary(), "reasons": REASONS}


class ExplainBody(BaseModel):
    question_id: str
    answer: str = Field(min_length=1)
    deep: bool = False
    confirmed: bool = False


@router.post("/practice/explain")
async def practice_explain(body: ExplainBody, services: SatServices = Services):
    q = _require_question(services, body.question_id)
    try:
        picture = services.bank.get_image(q.id, "question") if q.question_image else None
        out = await services.explanations.explain(
            q, body.answer, deep=body.deep, confirmed=body.confirmed, images=[picture] if picture else None,
            style=sat_profile.load_profile().tutor_style,
        )
    except (ClaudeUnavailable, OpusNotConfirmed) as exc:
        raise _model_errors(exc) from exc
    return {"text": out.text, "model": out.model, "cached": out.cached}


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class ChatBody(BaseModel):
    question_id: str
    answer: str = Field(min_length=1)
    explanation: str = Field(max_length=8000)
    history: list[ChatTurn] = Field(default_factory=list, max_length=40)
    message: str = Field(min_length=1, max_length=2000)

    @field_validator("message")
    @classmethod
    def _not_blank(cls, v):
        if not v.strip():
            raise ValueError("message is empty")
        return v.strip()


@router.post("/practice/chat")
async def practice_chat(body: ChatBody, services: SatServices = Services):
    q = _require_question(services, body.question_id)
    try:
        picture = services.bank.get_image(q.id, "question") if q.question_image else None
        out = await services.explanations.chat(
            q, body.answer, body.explanation, [t.model_dump() for t in body.history], body.message,
            images=[picture] if picture else None, style=sat_profile.load_profile().tutor_style,
        )
    except (ClaudeUnavailable, OpusNotConfirmed) as exc:
        raise _model_errors(exc) from exc
    return {"text": out.text, "model": out.model}


# ---- timed mock exam ------------------------------------------------------

class MockStartBody(BaseModel):
    n: int = Field(default=100, ge=1, le=200)
    minutes: int = Field(default=90, ge=5, le=240)


@router.post("/exam/mock/start")
async def mock_start(body: MockStartBody, services: SatServices = Services):
    """Draw a mock exam in the bank's own area mix. The timer lives in the page; nothing is stored until submit."""
    # A mock is a rehearsal of the real exam, so it uses only questions from the sample exams, never the tutor's AI-made ones.
    quota = allocate(services.bank.counts_by_skill(official_only=True), body.n)
    if not quota:
        raise _error(404, "bank_empty", "No official-style questions yet. Import a DECA sample exam in the Question bank.")
    drawn = [q for skill, k in quota.items() for q in services.bank.pick([skill], exclude=set(), n=k, official_only=True)]
    random.shuffle(drawn)
    return {"n": len(drawn), "minutes": body.minutes, "questions": [_public(q, services).model_dump() for q in drawn]}


class MockAnswer(BaseModel):
    question_id: str
    answer: str | None = None
    time_seconds: float | None = None


class MockSubmitBody(BaseModel):
    answers: list[MockAnswer] = Field(min_length=1, max_length=200)
    seconds_used: int = Field(ge=0)


@router.post("/exam/mock/submit")
async def mock_submit(body: MockSubmitBody, services: SatServices = Services):
    per_area: dict[str, list[int]] = {}
    misses, attempts, right = [], [], 0
    for a in body.answers:
        q = _require_question(services, a.question_id)
        given = (a.answer or "").strip() or None
        ok = bool(given) and grade(q, given)
        right += ok
        per_area.setdefault(q.skill_id, [0, 0])
        per_area[q.skill_id][0] += ok
        per_area[q.skill_id][1] += 1
        if not ok:
            misses.append({"question_id": q.id, "correct_answer": q.key, "student_answer": given})
        if given:
            attempts.append(Attempt(skill_id=q.skill_id, correct=ok, occurred_at=time.time(), source="mock",
                                    question_ref=q.id, student_answer=given, correct_answer=q.key,
                                    time_seconds=a.time_seconds))
    services.attempts.add_many(attempts)
    n = len(body.answers)
    by_area = [
        {"skill_id": s.id, "name": s.name, "correct": per_area[s.id][0], "n": per_area[s.id][1]}
        for s in EXAM_PACK.skills() if s.id in per_area
    ]
    services.mocks.add(correct=right, n=n, seconds=body.seconds_used, by_area=by_area)
    return {"correct": right, "n": n, "percent": round(100 * right / n), "seconds_used": body.seconds_used,
            "by_area": by_area, "misses": misses}


@router.get("/exam/mock/history")
async def mock_history(services: SatServices = Services):
    return {"exams": services.mocks.history()}


# ---- team decision making case coach --------------------------------------

class CaseNewBody(BaseModel):
    focus: str | None = Field(default=None, max_length=120)


class CaseReviewBody(BaseModel):
    case: CaseStudy
    response: str = Field(min_length=1, max_length=9000)

    @field_validator("response")
    @classmethod
    def _not_blank(cls, v):
        if not v.strip():
            raise ValueError("response is empty")
        return v


def _case_failure(exc: Exception) -> HTTPException:
    if isinstance(exc, CaseError):
        return _error(502, "case_parse_failed", str(exc))
    return _model_errors(exc)


@router.post("/case/new")
async def case_new(body: CaseNewBody, services: SatServices = Services):
    try:
        return (await generate_case(services.llm, body.focus)).model_dump()
    except (CaseError, ClaudeUnavailable, OpusNotConfirmed) as exc:
        raise _case_failure(exc) from exc


@router.post("/case/review")
async def case_review(body: CaseReviewBody, services: SatServices = Services):
    try:
        return (await review_case(services.llm, body.case, body.response)).model_dump()
    except (CaseError, ClaudeUnavailable, OpusNotConfirmed) as exc:
        raise _case_failure(exc) from exc


class GenerateBody(BaseModel):
    skill_id: str
    n: int = Field(default=5, ge=1, le=50)


class AreaName(BaseModel):
    name: str = Field(min_length=1, max_length=60)


@router.get("/areas")
async def list_areas(services: SatServices = Services):
    """Every exam area, with how many questions it has. Areas found in the student's own questions can be renamed."""
    from learndeca.sat.pack import CUSTOM_DOMAIN_NAME, load_custom_areas

    counts = services.bank.counts_by_skill()
    custom = load_custom_areas()
    return {"areas": [{"id": s.id, "name": s.name, "domain": d.name, "questions": counts.get(s.id, 0), "renamable": s.id in custom and d.name == CUSTOM_DOMAIN_NAME}
                      for d in EXAM_PACK.domains for s in d.skills]}


@router.post("/areas/{area_id}/name")
async def name_area(area_id: str, body: AreaName):
    from learndeca.sat.pack import rename_area

    if not rename_area(area_id, body.name):
        raise _error(404, "unknown_area", "Only areas found in your own questions can be renamed.")
    return {"ok": True}


@router.get("/bank/browse")
async def bank_browse(
    skill_id: str | None = None, source: str | None = None, q: str | None = None, offset: int = 0, limit: int = 20,
    services: SatServices = Services,
):
    """Look through the bank. Answers stay hidden: this is for finding and removing questions, not for peeking."""
    if source not in (None, "", "official", "ai"):
        raise _error(422, "bad_source", "Choose official-style or AI-made.")
    found, total = services.bank.browse(skill_id=skill_id or None, source=source or None, text=q, offset=offset, limit=limit)
    return {"total": total, "items": [_public(x, services).model_dump() for x in found]}


@router.post("/bank/generate")
async def bank_generate(body: GenerateBody, services: SatServices = Services):
    """The tutor writes new exam-style questions into the bank, each checked and marked as AI-written."""
    try:
        EXAM_PACK.skill(body.skill_id)
    except KeyError:
        raise _error(422, "unknown_area", "That isn't one of the exam areas.") from None
    try:
        done = await generate_questions(services.llm, services.bank, body.skill_id, body.n)
    except GenerateError as exc:
        raise _error(502, "generate_failed", str(exc)) from exc
    except (ClaudeUnavailable, OpusNotConfirmed) as exc:
        raise _model_errors(exc) from exc
    return {"added": len(done.added), "ids": done.added, "problems": done.problems}


@router.post("/bank/question/{question_id}/remove")
async def bank_question_remove(question_id: str, services: SatServices = Services):
    """Throw out a bad AI-written question. Official questions can't be removed this way."""
    result = services.bank.remove_generated(question_id)
    if result is None:
        raise _error(409, "official_question", "Only questions the tutor wrote can be removed here.")
    return {"removed": bool(result)}


# ---- routing, usage --------------------------------------------------

def _routing_view(routing: Routing) -> dict:
    """The routing settings for the browser. The helper's key is never sent back, only whether one is saved."""
    out = routing.model_dump()
    if routing.helper:
        out["helper"] = {**out["helper"], "api_key": "", "api_key_set": bool(routing.helper.api_key)}
    return out


@router.get("/settings/routing")
async def get_routing():
    return _routing_view(sat_llm.load_routing())


@router.put("/settings/routing")
async def put_routing(body: Routing):
    if body.helper and not body.helper.api_key:
        old = sat_llm.load_routing().helper
        if old and old.api_key and old.base_url == body.helper.base_url:
            body.helper.api_key = old.api_key   # the key box was left empty: keep the saved key
    sat_llm.save_routing(body)
    return _routing_view(body)


@router.get("/settings/helper/presets")
async def helper_presets():
    from learndeca.sat.helper import PRESETS

    return {"presets": PRESETS}


class HelperTestBody(BaseModel):
    base_url: str
    model: str
    api_key: str = ""


@router.post("/settings/helper/test")
async def helper_test(body: HelperTestBody):
    """Make one tiny request to find out whether the helper works. Saves nothing."""
    from learndeca.sat import helper as helper_mod

    key = body.api_key
    if not key:
        saved = sat_llm.load_routing().helper
        key = saved.api_key if saved and saved.base_url == body.base_url else ""
    try:
        done = await helper_mod.call_helper(sat_llm.HelperModel(base_url=body.base_url, model=body.model, api_key=key), "Reply with the single word OK.", [{"role": "user", "content": "Say OK."}])
    except helper_mod.HelperError as exc:
        raise _error(502, "helper_failed", str(exc)) from exc
    return {"ok": True, "model": done.model}


@router.get("/plan-status")
async def plan_status():
    """Is the student's AI plan out, and is a free helper standing in?"""
    from learndeca.sat import fallback

    return {"limit_active": fallback.limit_active(), "seconds_left": fallback.seconds_left(), "helper_set": sat_llm._usable_helper(sat_llm.load_routing()) is not None}


@router.get("/usage")
async def usage(services: SatServices = Services):
    return services.usage.totals()
