"""Whole-PDF question-bank imports that run in the background.

A book can be hundreds of pages, far more than one HTTP request should wait for. ``ImportJobs.start`` returns at
once; the parse runs as a task and the job's progress and results are polled. Per-batch results are cached by
``parse_bank_pdf``, so a cancelled or interrupted import resumes where it stopped.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
import logging
from pathlib import Path
import shutil
import threading
import uuid

from learndeca.sat.bank import BankStore
from learndeca.sat.bankimport import BankImportPreview, parse_bank_pdf
from learndeca.sat.deca_exam import import_deca_exam
from learndeca.sat.llm import ClaudeUnavailable, OpusNotConfirmed

logger = logging.getLogger(__name__)


@dataclass
class ImportJob:
    id: str
    filename: str
    state: str = "running"  # running | done | error | cancelled
    done: int = 0
    total: int = 0
    error: str | None = None
    found: int = 0
    #: Set for DECA sample exams, which are read in code and added to the bank as they are read.
    added: int | None = None
    stop: threading.Event = field(default_factory=threading.Event)
    preview: BankImportPreview = field(default_factory=BankImportPreview)
    task: asyncio.Task | None = None


class ImportJobs:
    def __init__(self) -> None:
        self._jobs: dict[str, ImportJob] = {}

    def start(
        self,
        pdf: Path,
        llm,
        *,
        confirmed_opus: bool,
        db_path: Path,
        filename: str,
        cleanup: Path | None = None,
        exam_store: BankStore | None = None,
    ) -> ImportJob:
        job = ImportJob(id=uuid.uuid4().hex, filename=filename)
        self._jobs[job.id] = job

        def on_progress(done: int, total: int, preview: BankImportPreview) -> None:
            job.done, job.total, job.preview, job.found = done, total, preview, len(preview.questions)

        def on_exam_progress(done: int, total: int, added: int) -> None:
            job.done, job.total, job.found = done, total, added

        async def run() -> None:
            try:
                if exam_store is not None:
                    result = await asyncio.to_thread(
                        import_deca_exam, pdf, exam_store, progress=on_exam_progress, cancel=job.stop
                    )
                    job.added, job.found = result.added, result.added
                    job.preview = BankImportPreview(questions=[], problems=result.problems)
                    job.state = "cancelled" if job.stop.is_set() else "done"
                else:
                    job.preview = await parse_bank_pdf(
                        pdf, llm, confirmed_opus=confirmed_opus, db_path=db_path, progress=on_progress
                    )
                    job.found = len(job.preview.questions)
                    job.state = "done"
            except asyncio.CancelledError:
                job.state = "cancelled"
            except (ClaudeUnavailable, OpusNotConfirmed) as exc:
                job.state, job.error = "error", getattr(exc, "hint", None) or str(exc)
            except Exception as exc:  # noqa: BLE001 - surface any failure on the job instead of losing it
                logger.exception("bank import failed")
                job.state, job.error = "error", f"Could not read this PDF: {exc}"
            finally:
                if cleanup:
                    shutil.rmtree(cleanup, ignore_errors=True)

        job.task = asyncio.get_running_loop().create_task(run())
        return job

    def get(self, job_id: str) -> ImportJob:
        return self._jobs[job_id]

    def cancel(self, job_id: str) -> None:
        job = self._jobs[job_id]
        if job.task and not job.task.done():
            job.state = "cancelled"
            job.stop.set()
            job.task.cancel()
