"""Turn a student's question-bank PDF into validated BankQuestions.

Text pages are batched into one Opus call each; image-only pages are rendered and sent one at a time to a
vision-capable model. Results are cached by file hash + page range, so re-uploading is free.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
import asyncio
import hashlib
import io
import json
from pathlib import Path

from pydantic import ValidationError
import pypdf

from learndeca.sat import llm as sat_llm
from learndeca.sat.bank import BankQuestion, validate_question
from learndeca.sat.db import connect, sat_db_path
from learndeca.sat.llm import SatTask
from learndeca.sat.pack import EXAM_PACK

def _system() -> str:
    """The reading instructions, naming every area as it stands now (areas found in earlier imports included)."""
    skills = "\n".join(f"- {s.id}: {s.name}" for s in EXAM_PACK.skills())
    return (
        "Extract every complete multiple-choice business or finance exam question from the provided pages as a JSON "
        'array (and nothing else). Each item: {"skill_id": str, "kind": "mcq", "difficulty": null, "passage_latex": null, '
        '"stem_latex": str, "choices": [{"label": "A", "text_latex": str}], "key": str, "rationale_text": str|null}. '
        "Write formulas and numbers as plain text exactly as printed (dollar amounts as $90,000), never LaTeX. "
        "Use the answer key shown in the document; if none is shown, set key to an empty string. "
        f"skill_id must be one of:\n{skills}"
    )


@dataclass
class PagePlan:
    pages: list[int]
    has_text: bool


@dataclass
class BankImportPreview:
    questions: list[BankQuestion] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    pages_via_vision: int = 0


def page_count(pdf_path: Path) -> int | None:
    """Number of pages, or ``None`` when the file can't be read as a PDF."""
    try:
        return len(pypdf.PdfReader(str(pdf_path)).pages)
    except Exception:  # noqa: BLE001 - an unreadable file is reported later by the parse itself
        return None


def _page_texts(pdf_path: Path, first_page: int | None = None, last_page: int | None = None) -> dict[int, str]:
    """Text of each page in the (1-based, inclusive) range, keyed by 0-based page index."""
    reader = pypdf.PdfReader(str(pdf_path))
    total = len(reader.pages)
    lo = max((first_page or 1) - 1, 0)
    hi = min(last_page or total, total)
    return {i: (reader.pages[i].extract_text() or "").strip() for i in range(lo, hi)}


def plan_pages(
    pdf_path: Path,
    batch: int = 3,
    first_page: int | None = None,
    last_page: int | None = None,
    texts: dict[int, str] | None = None,
) -> list[PagePlan]:
    texts = texts if texts is not None else _page_texts(pdf_path, first_page, last_page)
    plans: list[PagePlan] = []
    for index, text in texts.items():
        has_text = bool(text)
        last = plans[-1] if plans else None
        if has_text and last and last.has_text and len(last.pages) < batch:
            last.pages.append(index)
        else:
            plans.append(PagePlan(pages=[index], has_text=has_text))
    return plans


def _render_png(pdf_path: Path, page_index: int) -> bytes:
    import pypdfium2 as pdfium

    doc = pdfium.PdfDocument(str(pdf_path))
    try:
        image = doc[page_index].render(scale=1.5).to_pil()
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        return buffer.getvalue()
    finally:
        doc.close()


def _file_digest(path: Path) -> str:
    h = hashlib.sha1()
    with path.open("rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def _json_array(text: str) -> list:
    start, end = text.find("["), text.rfind("]")
    if start < 0 or end <= start:
        raise ValueError("no JSON array in the model reply")
    data = json.loads(text[start : end + 1])
    if not isinstance(data, list):
        raise ValueError("model reply was not a JSON array")
    return data


async def parse_bank_pdf(
    pdf_path: Path,
    llm=sat_llm.complete,
    *,
    confirmed_opus: bool = False,
    db_path: Path | None = None,
    first_page: int | None = None,
    last_page: int | None = None,
    progress: Callable[[int, int, BankImportPreview], None] | None = None,
) -> BankImportPreview:
    pdf_path = Path(pdf_path)
    db_path = db_path or sat_db_path()
    digest = await asyncio.to_thread(_file_digest, pdf_path)
    with connect(db_path) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS bank_parse_cache (key TEXT PRIMARY KEY, items_json TEXT NOT NULL)")
    texts = await asyncio.to_thread(_page_texts, pdf_path, first_page, last_page)
    preview = BankImportPreview()
    seen: set[str] = set()

    plans = plan_pages(pdf_path, texts=texts)
    for number, plan in enumerate(plans, 1):
        try:
            label = f"pages {plan.pages[0] + 1}-{plan.pages[-1] + 1}" if len(plan.pages) > 1 else f"page {plan.pages[0] + 1}"
            key = f"{digest}:{plan.pages[0]}-{plan.pages[-1]}"
            with connect(db_path) as conn:
                row = conn.execute("SELECT items_json FROM bank_parse_cache WHERE key=?", (key,)).fetchone()
            if row:
                items = json.loads(row[0])
            else:
                if plan.has_text:
                    body = "\n\n".join(f"--- page {i + 1} ---\n{texts[i]}" for i in plan.pages)
                    done = await llm(SatTask.PDF_PARSE, _system(), [{"role": "user", "content": body}], confirmed=confirmed_opus)
                else:
                    png = await asyncio.to_thread(_render_png, pdf_path, plan.pages[0])
                    done = await llm(
                        SatTask.IMPORT_VISION, _system(),
                        [{"role": "user", "content": f"Extract the questions on {label} (image attached)."}],
                        images=[png],
                    )
                try:
                    items = _json_array(done.text)
                except ValueError as exc:
                    preview.problems.append(f"{label}: {exc}")
                    continue
                with connect(db_path) as conn:
                    conn.execute("INSERT OR REPLACE INTO bank_parse_cache VALUES (?,?)", (key, json.dumps(items)))
            if not plan.has_text:
                preview.pages_via_vision += 1
            for n, item in enumerate(items):
                try:
                    ident = hashlib.sha1(f"{digest}|{json.dumps(item, sort_keys=True)}".encode()).hexdigest()[:12]
                    q = BankQuestion.model_validate({**item, "id": item.get("id") or ident, "source": f"upload:{pdf_path.name}"})
                    validate_question(q, EXAM_PACK)
                except (ValidationError, ValueError, TypeError) as exc:
                    preview.problems.append(f"{label}, item {n + 1}: {exc}")
                    continue
                if q.id not in seen:
                    seen.add(q.id)
                    preview.questions.append(q)
        finally:
            if progress:
                progress(number, len(plans), preview)
    return preview
