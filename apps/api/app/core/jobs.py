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

from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.core.config import get_settings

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
