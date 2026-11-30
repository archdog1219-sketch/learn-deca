"""Import a DECA sample exam PDF without a language model.

The exam is published as a PDF in two parts: the numbered questions with lettered choices, then a descriptive key.
Each key entry gives the right letter, the rationale, and ``SOURCE: FI:093 Explain the nature of balance sheets``,
the performance indicator the question tests. Its two-letter prefix is the instructional area (FI, PD, ...), which is
what questions are filed under. Everything is on the page as text, so it is read in code.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
import hashlib
from pathlib import Path
import re
import threading

import pypdfium2 as pdfium

from learndeca.sat.bank import BankQuestion, BankStore, Choice
from learndeca.sat.pack import register_area

_QUESTION_HEADER = re.compile(r"^Test\s+(\d+)\b.*\bEXAM\s+\d+\s*$", re.I)
_KEY_HEADER = re.compile(r"^Test\s+(\d+)\b.*\bEXAM\s*[—–-]+\s*KEY\b", re.I)
_FURNITURE = re.compile(r"^(Test\s+\d+\b.*|Copyright\s*©.*)$")
_QUESTION_START = re.compile(r"^(\d{1,3})\.\s+(.*)$")
_CHOICE_START = re.compile(r"^([A-D])\.\s+(.*)$")
_KEY_START = re.compile(r"^(\d{1,3})\.\s+([A-D])\s*$")
_SOURCE = re.compile(r"^SOURCE:\s*(.*)$")
_INDICATOR = re.compile(r"^([A-Z]{2}):(\d{3})\s*(.*)$")
_MD_SPECIAL = re.compile(r"([\\`*_$<>~|#\[\]])")
OTHER = "other"


@dataclass
class DecaResult:
    questions: list[BankQuestion] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    added: int = 0
    question_ids: list[str] = field(default_factory=list)


def _md(text: str) -> str:
    """Make PDF text safe to render as markdown + math: dollar amounts and blanks (``_____``) are special."""
    return _MD_SPECIAL.sub(r"\\\1", text)


def _lines(page: str) -> list[str]:
    return [ln.strip() for ln in page.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip()]


def _join(parts: list[str]) -> str:
    return re.sub(r"\s+", " ", " ".join(parts)).strip()


def _split_pages(pages: list[str]) -> tuple[list[str], list[str], str | None]:
    """Question lines, key lines (page furniture removed) and the test number."""
    question_lines: list[str] = []
    key_lines: list[str] = []
    test_no: str | None = None
    for page in pages:
        lines = _lines(page)
        if not lines:
            continue
        if m := _KEY_HEADER.match(lines[0]):
            target, test_no = key_lines, test_no or m.group(1)
        elif m := _QUESTION_HEADER.match(lines[0]):
            target, test_no = question_lines, test_no or m.group(1)
        else:
            continue  # the cover page or anything else
        target += [ln for ln in lines if not _FURNITURE.match(ln)]
    return question_lines, key_lines, test_no


def _parse_questions(lines: list[str]) -> dict[int, dict]:
    """Numbered questions in order. A new number is only accepted when it is the next one in sequence."""
    found: dict[int, dict] = {}
    current: dict | None = None
    segment: list[str] | None = None
    expected = 1
    for ln in lines:
        if (m := _QUESTION_START.match(ln)) and int(m.group(1)) == expected:
            current = {"stem": [m.group(2)], "choices": []}
            found[expected] = current
            segment = current["stem"]
            expected += 1
        elif current is not None and (c := _CHOICE_START.match(ln)) and c.group(1) == "ABCD"[len(current["choices"]) : len(current["choices"]) + 1]:
            segment = [c.group(2)]
            current["choices"].append((c.group(1), segment))
        elif segment is not None:
            segment.append(ln)
    return found


def _parse_key(lines: list[str]) -> dict[int, dict]:
    entries: dict[int, list[str]] = {}
    letters: dict[int, str] = {}
    current: list[str] | None = None
    expected = 1
    for ln in lines:
        if (m := _KEY_START.match(ln)) and int(m.group(1)) == expected:
            current = entries.setdefault(expected, [])
            letters[expected] = m.group(2)
            expected += 1
        elif current is not None:
            current.append(ln)
    out: dict[int, dict] = {}
    for n, body in entries.items():
        rationale: list[str] = []
        sources: list[list[str]] = []
        for ln in body:
            if m := _SOURCE.match(ln):
                sources.append([m.group(1)])
            elif sources:
                sources[-1].append(ln)  # a wrapped source line
            else:
                rationale.append(ln)
        indicator = None
        for src in sources:
            if m := _INDICATOR.match(src[0]):
                indicator = f"{m.group(1)}:{m.group(2)} {_join([m.group(3), *src[1:]])}".strip()
                break
        out[n] = {"key": letters[n], "rationale": _join(rationale), "indicator": indicator}
    return out


def parse_deca_pages(pages: list[str], *, source_name: str) -> DecaResult:
    result = DecaResult()
    question_lines, key_lines, test_no = _split_pages(pages)
    keys = _parse_key(key_lines)
    if not keys:
        result.problems.append("No answer key found. Is this a DECA sample exam PDF that includes its key?")
        return result
    source = f"DECA sample exam (Test {test_no})" if test_no else f"DECA exam {source_name}"
    for n, q in _parse_questions(question_lines).items():
        if len(q["choices"]) != 4:
            result.problems.append(f"Question {n}: expected 4 choices, found {len(q['choices'])}; skipped.")
            continue
        key = keys.get(n)
        if key is None:
            result.problems.append(f"Question {n}: no answer key found; skipped.")
            continue
        stem = _md(_join(q["stem"]))
        choices = [Choice(label=label, text_latex=_md(_join(parts))) for label, parts in q["choices"]]
        # A two-letter prefix the app has not seen (any other DECA cluster's areas) becomes an area of its own, named by its code until the student renames it.
        area = (register_area(key["indicator"][:2]) if key["indicator"] else None) or OTHER
        digest = hashlib.sha1("|".join([stem, *[c.text_latex for c in choices]]).encode()).hexdigest()[:10]
        result.questions.append(
            BankQuestion(
                id=f"deca-{digest}", skill_id=area, kind="mcq", stem_latex=stem,
                choices=choices, key=key["key"], source=source,
                rationale_text=_md(key["rationale"]) or None, indicator=key["indicator"],
            )
        )
    return result


def _read_pages(path: Path) -> list[str]:
    doc = pdfium.PdfDocument(str(path))
    try:
        return [doc[i].get_textpage().get_text_range() for i in range(len(doc))]
    finally:
        doc.close()


def is_deca_exam(pdf_path: Path) -> bool:
    """True for the layout above: an MBA Research cover and a ``... EXAM-KEY`` section."""
    try:
        pages = _read_pages(Path(pdf_path))
    except Exception:  # noqa: BLE001 - not a readable PDF, so not ours
        return False
    head = " ".join(pages[:2])
    return "MBA Research" in head and any(_KEY_HEADER.match(next(iter(_lines(p)), "")) for p in pages)


def import_deca_exam(
    pdf_path: Path,
    store: BankStore,
    *,
    progress: Callable[[int, int, int], None] | None = None,
    cancel: threading.Event | None = None,
) -> DecaResult:
    pages = _read_pages(Path(pdf_path))
    if progress:
        progress(0, 1, 0)
    result = parse_deca_pages(pages, source_name=Path(pdf_path).name)
    if cancel is not None and cancel.is_set():
        return result
    result.question_ids = [q.id for q in result.questions]
    result.added = store.add_many(result.questions)
    if progress:
        progress(1, 1, result.added)
    return result
