"""Classification orchestration: selects unclassified questions, classifies
them concurrently (app/core/parallel.py — the SAME executor extraction uses,
per instruction, rather than a second implementation), and persists results.

Idempotent and resumable by construction: a question is only ever selected
when `subject IS NULL`, so a question that's already been classified is
never reprocessed, and a job interrupted partway through picks up exactly
where it left off on the next run — no separate checkpoint state needed.
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy.orm import Session, selectinload

from app.ai_pipeline.classifier import classify_question
from app.ai_pipeline.confidence import REVIEW_PRIORITY_THRESHOLD, compute_overall_confidence
from app.core.config import get_settings
from app.core.parallel import run_concurrent
from app.questions.classification_models import ClassificationJob
from app.questions.models import Question

logger = logging.getLogger("conceptdna.classification")

# Same reasoning as workers/tasks.py's PAGE_MAX_RETRIES — a local constant,
# not user-configurable (yet): nobody's asked for that granularity.
QUESTION_MAX_RETRIES = 2


def _now():
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class _PendingQuestion:
    """Plain, detached data for one question — deliberately NOT the ORM
    object. Worker threads must never touch a SQLAlchemy-managed attribute:
    the session's default expire_on_commit=True invalidates every loaded
    object after each commit, so a worker reading even an already-loaded
    attribute (e.g. `.stem_text`) can race the main thread's next commit and
    trigger "session is provisioning a new connection; concurrent operations
    are not permitted" — reproduced empirically, not a hypothetical. Building
    this snapshot up front (in the main thread, before any concurrency
    starts) means a worker touches plain Python values only."""

    id: uuid.UUID
    stem_text: str
    options: list[str]


def select_unclassified(db: Session, upload_id: uuid.UUID | None) -> list[Question]:
    """The single source of truth for "what still needs classifying" — used
    both to size a new job and, implicitly, to make re-runs resumable.
    Eager-loads `options` since the caller needs them to build the
    detached snapshot below without a second round of lazy-loading."""
    query = db.query(Question).options(selectinload(Question.options)).filter(Question.subject.is_(None))
    if upload_id is not None:
        query = query.filter(Question.upload_id == upload_id)
    return query.order_by(Question.source_page_number, Question.source_question_number).all()


def _to_pending(question: Question) -> _PendingQuestion:
    return _PendingQuestion(
        id=question.id,
        stem_text=question.stem_text or "",
        options=[o.content for o in sorted(question.options, key=lambda o: o.order_index)],
    )


def _classify_one(pending: _PendingQuestion, declared_topics: str | None, upload_id) -> dict:
    """Runs in a worker thread. `pending` is plain data — see
    _PendingQuestion's docstring for why this must never be the ORM object."""
    classification, model_used = classify_question(
        pending.stem_text, pending.options, declared_topics, upload_id=upload_id
    )
    return {"classification": classification, "model_used": model_used}


def run_classification_job(db: Session, job: ClassificationJob) -> dict:
    """Runs one ClassificationJob to completion.

    Call with a fresh, single-threaded SessionLocal() — same pattern as
    workers/tasks.py's extract_upload. Progress (questions_done/_retried,
    failed_questions) commits after every question, so it's visible via the
    admin API while the job is still running, not only at the end.
    """
    settings = get_settings()

    job.status = "running"
    job.started_at = _now()
    db.commit()

    questions = select_unclassified(db, job.upload_id)
    job.questions_total = len(questions)
    db.commit()

    # Snapshot everything workers need as plain data, and keep an id->ORM
    # lookup for the main thread to apply results afterward. Built once, up
    # front, before any concurrency starts.
    by_id = {q.id: q for q in questions}
    pending = [_to_pending(q) for q in questions]
    upload_id = job.upload_id

    done = 0
    retried = 0
    failed: list[dict] = []

    for r in run_concurrent(
        pending,
        lambda pq: _classify_one(pq, None, upload_id),
        max_workers=settings.ai_pipeline_max_workers,
        max_retries=QUESTION_MAX_RETRIES,
    ):
        pending_q = r.item
        question = by_id[pending_q.id]
        if r.ok:
            classification = r.result["classification"]
            model_used = r.result["model_used"]
            question.subject = classification.subject
            question.chapter = classification.chapter
            question.topic = classification.topic
            question.difficulty = classification.difficulty
            question.estimated_time_seconds = classification.estimated_time_seconds
            question.classification_confidence = classification.model_confidence
            question.confidence_score = compute_overall_confidence(
                question.extraction_confidence,
                question.classification_confidence,
                question.validation_confidence,
                question.answer_key_confidence,
            )
            # Reassign (not mutate in place) so SQLAlchemy's change tracking
            # picks it up — the same pattern extraction's `extra` column
            # already relies on.
            extra = dict(question.extra or {})
            extra["classification"] = {
                "model": model_used,
                "model_confidence": classification.model_confidence,
                "uncertainty_notes": classification.uncertainty_notes,
            }
            # The top-level flag the review UI's "Priority" badge reads —
            # recomputed from the new overall score, not left stale at
            # whatever extraction alone found. A classification with low
            # confidence can newly surface a question extraction was fine with.
            extra["needs_priority_review"] = (question.confidence_score or 0) < REVIEW_PRIORITY_THRESHOLD
            question.extra = extra
            done += 1
        else:
            failed.append(
                {
                    "question_id": str(pending_q.id),
                    "error": f"{type(r.error).__name__}: {r.error}",
                    "attempts": r.attempts,
                }
            )
            logger.error(
                "Question %s classification failed after %s attempt(s): %s",
                pending_q.id, r.attempts, r.error,
            )

        if r.attempts > 1:
            retried += 1

        job.questions_done = done
        job.questions_retried = retried
        job.failed_questions = failed
        job.last_progress_at = _now()
        db.commit()

    job.finished_at = _now()
    if failed:
        # Per Rules.md: a partial failure must stay visible to Admin, not
        # just the questions that did work.
        job.status = "failed"
        job.error_message = (
            f"{len(failed)}/{len(questions)} question(s) failed after retries — see failed_questions."
        )
    else:
        job.status = "succeeded"
    db.commit()

    return {
        "job_id": str(job.id),
        "questions_total": len(questions),
        "questions_done": done,
        "questions_failed": len(failed),
        "questions_retried": retried,
    }
