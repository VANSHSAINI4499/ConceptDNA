"""Celery orchestration for QuestionPaperIngestionJob (plan §7 Phase 10.5
admin endpoint). Thin, matching every other stage's split — the real
pipeline logic is entirely `ingest.run_ingestion` / `persistence.
persist_ingestion`, both unchanged; this module's only job is staging-file
download and job/TestPaper bookkeeping around those two calls.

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

from sqlalchemy.orm import Session

from app.ai_pipeline.pdf_ingest.ingest import UploadedFile, run_ingestion
from app.ai_pipeline.pdf_ingest.persistence import load_existing_fingerprints, persist_ingestion
from app.core import storage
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
    run_result = run_ingestion(
        UploadedFile(question_filename, question_bytes),
        UploadedFile(solution_filename, solution_bytes),
        admin_selected_standard=test_paper.standard,
        subject_fixed_range_fallback=SUBJECT_FIXED_RANGE_FALLBACK,
        existing_fingerprints=existing_fingerprints,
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
