"""Celery orchestration for QuestionPaperIngestionJob (plan §7 Phase 10.5
admin endpoint). Thin, matching every other stage's split — this module's
own job is staging-file download and job/TestPaper bookkeeping, not the
extraction logic itself.

LOCAL_EXTRACTION_PIPELINE.md Phase 14 — two real, permanent engines, chosen
per job via `job.extraction_engine` (an explicit admin choice at upload/
retry time, defaulting to `settings.document_extraction_engine`): `"gemini"`
routes to the original `ingest.run_ingestion`/`persistence.persist_ingestion`
(deterministic text-layer parsing, with a Gemini vision fallback available
for corrupted-text pages — unchanged); `"local"` routes to
`local_extraction.pipeline.run`/`persist.persist_local_extraction` (the new
OCR/ML pipeline, Phases 3-13). Neither ever silently falls back to the
other on failure — a failed job stays failed with its own real error,
retried only on explicit admin action (see `retry_question_paper_ingestion`).

Per the Phase 14 requirement that "the Celery task MUST NOT directly depend
on either implementation," `run_question_paper_ingestion_job` itself never
branches on `job.extraction_engine` or names either pipeline — it asks
`get_job_extraction_engine(job.extraction_engine)` (an `ExtractionEngineFactory`
equivalent) for a `JobExtractionEngine` and calls `.run(...)` on it. Each
concrete engine class is a thin wrapper around the pre-existing, unchanged
functions below (moved into methods, not rewritten) — this is a real
compliance fix for the interface requirement, not a behavior change, and
every existing test's `@patch(".../run_ingestion")`-style target still
resolves, since patching a module-level name intercepts it regardless of
whether a class method or a plain function reads it.

Known simplification, stated rather than silently assumed: `run_ingestion`
runs pairing -> extract -> map -> validate as one atomic call with no
intermediate progress callback, so `TestPaper.ingestion_status` can't
actually observe real boundaries between "extracting"/"mapping"/
"validating" today — it goes from "processing" straight to a final state.
Splitting `run_ingestion` into stage-reporting callbacks is real, separate
work, not done here.
"""

import logging
import uuid
from datetime import datetime, timezone
from typing import Protocol

from sqlalchemy.orm import Session

from app.ai_pipeline.local_extraction.persist import persist_local_extraction
from app.ai_pipeline.local_extraction.pipeline import run as run_local_extraction
from app.ai_pipeline.pdf_ingest.ingest import UploadedFile, run_ingestion
from app.ai_pipeline.pdf_ingest.persistence import load_existing_fingerprints, persist_ingestion
from app.ai_pipeline.pdf_ingest.vision_recovery import default_page_reader
from app.core import storage
from app.core.config import get_settings
from app.questions.source_document_models import QuestionPaperIngestionJob, TestPaper

logger = logging.getLogger("conceptdna.pdf_ingest")

# Deliberately no fixed subject ranges passed here — subject_assignment.py's
# own docstring is explicit that fixed ranges are a per-paper fallback, not
# a global default. Real header detection (the answer key's own subject
# blocks) is the primary signal and has covered every paper seen so far;
# a paper whose answer key doesn't label subjects clearly comes back with
# unresolved subjects, correctly flagged needs_review, rather than this
# endpoint silently guessing a range that might not match its layout.
SUBJECT_FIXED_RANGE_FALLBACK = None


def _now() -> datetime:
    return datetime.now(timezone.utc)


def staging_key(job_id: uuid.UUID, which: str) -> str:
    return f"question_paper_ingestion_jobs/{job_id}/{which}.pdf"


class JobExtractionEngine(Protocol):
    """The Phase 14 `DocumentExtractionEngine` requirement at the job-
    orchestration level: whatever runs a queued `QuestionPaperIngestionJob`
    to completion (bookkeeping, extraction, persistence) implements this,
    so `run_question_paper_ingestion_job` never names either concrete
    implementation."""

    def run(
        self,
        db: Session,
        job: QuestionPaperIngestionJob,
        test_paper: TestPaper,
        *,
        question_filename: str,
        question_bytes: bytes,
        solution_filename: str,
        solution_bytes: bytes,
        admin_id: uuid.UUID,
        existing_fingerprints: frozenset[str],
    ) -> dict: ...


class GeminiJobExtractionEngine:
    """`job.extraction_engine == "gemini"` — the original, unchanged
    text-layer/Gemini-vision-fallback path (`ingest.run_ingestion` +
    `persistence.persist_ingestion`). Logic moved here verbatim from the
    pre-factory version of this module; not rewritten."""

    def run(
        self,
        db: Session,
        job: QuestionPaperIngestionJob,
        test_paper: TestPaper,
        *,
        question_filename: str,
        question_bytes: bytes,
        solution_filename: str,
        solution_bytes: bytes,
        admin_id: uuid.UUID,
        existing_fingerprints: frozenset[str],
    ) -> dict:
        run_result = run_ingestion(
            UploadedFile(question_filename, question_bytes),
            UploadedFile(solution_filename, solution_bytes),
            admin_selected_standard=test_paper.standard,
            subject_fixed_range_fallback=SUBJECT_FIXED_RANGE_FALLBACK,
            existing_fingerprints=existing_fingerprints,
            read_page=default_page_reader,
            recovery_dpi=get_settings().vision_recovery_dpi,
        )

        if not run_result.report.get("success"):
            # Pairing failing here despite the router's own synchronous
            # pre-check passing should not happen in practice (pairing is a
            # pure function of the same bytes/filenames) — handled anyway
            # rather than assumed impossible.
            test_paper.ingestion_status = "needs_review"
            job.status = "failed"
            job.report = run_result.report
            job.error_message = "; ".join(run_result.report.get("errors", [])) or "Ingestion did not succeed."
            job.finished_at = _now()
            db.commit()
            return run_result.report

        persist_ingestion(
            db,
            run_result,
            question_file_name=question_filename,
            question_file_bytes=question_bytes,
            solution_file_name=solution_filename,
            solution_file_bytes=solution_bytes,
            uploaded_by=admin_id,
            admin_selected_standard=test_paper.standard,
            existing_test_paper_id=test_paper.id,
        )

        job.status = "succeeded"
        job.report = run_result.report
        job.finished_at = _now()
        db.commit()

        return run_result.report


class LocalJobExtractionEngine:
    """`job.extraction_engine == "local"` — the OCR/ML pipeline (Phases
    3-13): `local_extraction.pipeline.run` + `persist.persist_local_extraction`.
    Mirrors the Gemini engine's job/TestPaper bookkeeping exactly; only the
    extraction+persistence calls differ. Logic moved here verbatim from the
    pre-factory `_run_local_extraction_job`; not rewritten."""

    def run(
        self,
        db: Session,
        job: QuestionPaperIngestionJob,
        test_paper: TestPaper,
        *,
        question_filename: str,
        question_bytes: bytes,
        solution_filename: str,
        solution_bytes: bytes,
        admin_id: uuid.UUID,
        existing_fingerprints: frozenset[str],
    ) -> dict:
        job.page_count = None  # set below once the question document is classified
        result = run_local_extraction(
            question_bytes, solution_bytes, job_id=str(job.id),
            expected_max=test_paper.total_questions or 180, existing_fingerprints=existing_fingerprints,
        )
        job.page_count = result.question_document.page_count
        job.pages_done = sum(1 for r in result.page_results if not r.failed)

        report = {
            "success": result.status != "failed",
            "status": result.status,
            "total_questions": len(result.validation.questions),
            "validated_count": result.validation.validated_count,
            "flagged_count": result.validation.flagged_count,
            "duplicate_count": result.validation.duplicate_count,
            "errors": [e.message for e in result.errors],
        }

        if result.status == "failed":
            test_paper.ingestion_status = "needs_review"
            job.status = "failed"
            job.report = report
            job.error_message = "; ".join(report["errors"]) or "Local extraction did not succeed."
            job.finished_at = _now()
            db.commit()
            return report

        persist_local_extraction(
            db, result,
            question_file_name=question_filename, question_file_bytes=question_bytes,
            solution_file_name=solution_filename, solution_file_bytes=solution_bytes,
            uploaded_by=admin_id, admin_selected_standard=test_paper.standard,
            existing_test_paper_id=test_paper.id,
        )

        job.status = result.status  # "succeeded" or "partial"
        job.report = report
        job.finished_at = _now()
        db.commit()

        return report


def get_job_extraction_engine(name: str) -> JobExtractionEngine:
    """`ExtractionEngineFactory` equivalent (LOCAL_EXTRACTION_PIPELINE.md
    Phase 14). The only place in this module that names a concrete engine
    class — `run_question_paper_ingestion_job` itself only ever calls
    `.run(...)` on whatever this returns."""
    if name == "local":
        return LocalJobExtractionEngine()
    if name == "gemini":
        return GeminiJobExtractionEngine()
    raise RuntimeError(f"Unknown extraction_engine {name!r}; expected 'local' or 'gemini'.")


def run_question_paper_ingestion_job(
    db: Session,
    job: QuestionPaperIngestionJob,
    *,
    question_filename: str,
    solution_filename: str,
    admin_id: uuid.UUID,
) -> dict:
    test_paper = db.get(TestPaper, job.test_paper_id)
    if test_paper is None:
        raise RuntimeError(f"Missing test_paper {job.test_paper_id} for job {job.id}.")

    test_paper.ingestion_status = "processing"
    db.commit()

    question_bytes = storage.get_bytes(staging_key(job.id, "question"))
    solution_bytes = storage.get_bytes(staging_key(job.id, "solution"))

    existing_fingerprints = load_existing_fingerprints(db)

    # LOCAL_EXTRACTION_PIPELINE.md Phase 14 — a real, explicit per-job
    # choice, stored on the job itself at upload/retry time. Never read the
    # global default setting here — that only supplies what a NEW job's
    # `extraction_engine` gets pre-filled with (app/admin/router.py); once a
    # job exists, its own stored choice is authoritative, and it never
    # silently falls back to the other engine on failure. Resolved through
    # the factory above, not a direct import of either implementation.
    engine = get_job_extraction_engine(job.extraction_engine)
    return engine.run(
        db, job, test_paper,
        question_filename=question_filename, question_bytes=question_bytes,
        solution_filename=solution_filename, solution_bytes=solution_bytes,
        admin_id=admin_id, existing_fingerprints=existing_fingerprints,
    )
