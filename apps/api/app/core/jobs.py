"""Shared stale-job reconciliation for the four AI-pipeline job tables
(ExtractionJob, ClassificationJob, ValidationJob, AnswerKeyJob).

Why this exists: a job's own code only ever sets status="succeeded"/"failed"
at its own natural end (normal return, or an except block catching a Python
exception) — a hard kill (process crash, SIGKILL, a redeploy that yanks the
worker out from under a running job) bypasses both paths entirely, since
there's no code left running to update anything. No amount of try/except
inside the job can fix that; the row is just left saying "running" forever,
which is exactly what happened to a real answer-key job this session.

The fix isn't detecting the kill (impossible from inside the killed
process) — it's noticing, from the OUTSIDE, that a "running" job has gone
quiet for too long. Every job already commits progress incrementally
per-item; last_progress_at rides along on those same commits, so a job that
crashed mid-run has a real, meaningful "last time anything happened"
timestamp to check against — not just "started_at ages ago," which would
also be true of a job that's just slow.

A second, distinct failure mode found live: a job can also die before it
ever reaches "running" at all (e.g. a crash while loading the row the job
is even about — see the extract_upload worker-startup bug this covered),
leaving it stuck at "queued" forever with no started_at/last_progress_at to
check. Those are caught the same way, just anchored on created_at instead.
"""

import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.core.config import get_settings

logger = logging.getLogger("conceptdna.jobs")

STALE_JOB_MESSAGE = (
    "No progress recorded for longer than the stale-job threshold — the worker likely "
    "crashed, was killed, or the process was redeployed mid-run. Safe to start a new job "
    "for the same scope: already-completed items won't be reprocessed (selection is "
    "idempotent), so a fresh run picks up exactly where this one stopped."
)


def reconcile_stale_jobs(db: Session, model: type, stale_after_seconds: int | None = None) -> int:
    """Flips any `model` row stuck in status="running" with no recent
    progress, OR stuck in status="queued" and never picked up at all, to
    "paused". Call this before creating a new job of the same type — the
    one hook point that exists today without a scheduler/cron. Returns how
    many rows were reconciled (0 is the normal case).
    """
    threshold = stale_after_seconds if stale_after_seconds is not None else get_settings().stale_job_threshold_seconds
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=threshold)

    stale = (
        db.query(model)
        .filter(
            or_(
                and_(
                    model.status == "running",
                    or_(
                        model.last_progress_at < cutoff,
                        and_(model.last_progress_at.is_(None), model.started_at < cutoff),
                    ),
                ),
                and_(model.status == "queued", model.created_at < cutoff),
            )
        )
        .all()
    )
    for job in stale:
        job.status = "paused"
        job.error_message = STALE_JOB_MESSAGE
        job.finished_at = datetime.now(timezone.utc)
    if stale:
        db.commit()
    return len(stale)


# --- Extraction-completion reconciliation -----------------------------------
#
# Distinct problem from staleness above: an ExtractionJob can end up
# genuinely stuck at status="failed" (or "paused") even though the upload it
# belongs to now has every question, fully covered, sitting in `questions` —
# e.g. a transient network error (RemoteProtocolError, SSL EOF) killed the
# ORIGINAL job outside run_concurrent's per-page isolation, and whatever
# later filled in the rest (scripts/backfill_missing_pages.py, or any other
# recovery path) never touched that job row's status/pages_done/error_message
# — only the CLI's own "nudge" of questions_extracted, if that.
#
# Per Rules.md and ExtractionJob's own docstring, the fix is never to
# overwrite or delete that row — a real failure happened and the row is the
# audit trail for it. Instead, once the upload's actual data is verifiably
# complete (build_report's own missing-question/zero-yield-page check — the
# same authoritative definition of "done" extract_upload itself already
# uses), insert a NEW succeeded ExtractionJob row that carries accurate
# final counters, and leave the old failed row exactly as it was.


def reconcile_completed_extraction_job(
    db: Session,
    upload_id: "uuid.UUID",
    *,
    pdf_bytes: bytes | None = None,
):
    """Checks whether `upload_id`'s latest ExtractionJob understates reality
    (says failed/paused while the upload's data is actually complete) and, if
    so, inserts a reconciliation row. Returns the new ExtractionJob if one
    was inserted, else None (the common case — nothing to do).

    Safe to call often: a job already "succeeded", or still genuinely
    "queued"/"running", is left untouched and this is a no-op. Building the
    completeness report re-fetches the source PDF from storage when
    `pdf_bytes` isn't supplied, so callers that already have the PDF in hand
    (extract_upload, mid-run) should pass it; callers that don't (an API
    request reading upload state) pay one extra storage fetch only in the
    rare case there's actually something to reconcile — the common
    already-succeeded case returns before ever touching storage.
    """
    # Imported here, not at module top: avoids app.core.jobs (a low-level,
    # dependency-light utility used from workers/tasks.py, admin/router.py,
    # and scripts) pulling in the AI pipeline / storage / question ORM stack
    # for every caller that only ever uses reconcile_stale_jobs above.
    from app.ai_pipeline.quality_report import build_report
    from app.questions.ingestion_models import ExtractionJob, Upload

    upload = db.get(Upload, upload_id)
    if upload is None:
        return None

    latest = (
        db.query(ExtractionJob)
        .filter(ExtractionJob.upload_id == upload_id)
        .order_by(ExtractionJob.created_at.desc())
        .first()
    )
    # Nothing to reconcile: no job at all, already succeeded, or genuinely
    # still in flight (don't second-guess a job that hasn't finished yet).
    if latest is None or latest.status in ("succeeded", "queued", "running"):
        return None

    report = build_report(db, upload_id, pdf_bytes=pdf_bytes)
    is_complete = not report["missing_question_numbers"] and not report["pages_with_extraction_failures"]
    if not is_complete:
        return None

    logger.warning(
        "Upload %s has complete extraction data (%s/%s questions, 0 missing, 0 zero-yield "
        "pages) but its latest ExtractionJob %s still says '%s' (%s) — inserting a "
        "reconciliation row rather than leaving the admin UI showing a stale failure.",
        upload_id, report["extracted_question_count"], report["expected_question_count"],
        latest.id, latest.status, latest.error_message,
    )

    now = datetime.now(timezone.utc)
    reconciled = ExtractionJob(
        upload_id=upload_id,
        status="succeeded",
        pages_total=upload.page_count,
        pages_done=upload.page_count,
        questions_extracted=report["extracted_question_count"],
        failed_pages=[],
        # Provenance lives in quality_report (existing JSONB column, no
        # migration needed) rather than a new column — keeps this a data
        # reconciliation, not a schema change.
        quality_report={**report, "reconciled_from_job_id": str(latest.id), "reconciled_at": now.isoformat()},
        error_message=None,
        started_at=now,
        finished_at=now,
        last_progress_at=now,
    )
    db.add(reconciled)
    if upload.status != "extracted":
        upload.status = "extracted"
    db.commit()
    return reconciled
