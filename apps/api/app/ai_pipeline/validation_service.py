"""Validation orchestration: selects already-extracted (and usually already-
classified) questions with no validation result yet, validates them
concurrently (app/core/parallel.py — the same executor extraction and
classification use), and persists results.

Idempotent and resumable by construction: a question is only ever selected
when `validation_confidence IS NULL`, so a question that's already been
validated is never reprocessed, and a job interrupted partway through picks
up exactly where it left off — same reasoning as classification_service.py.
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy.orm import Session, selectinload

from app.ai_pipeline.confidence import REVIEW_PRIORITY_THRESHOLD, compute_overall_confidence, score_validation
from app.ai_pipeline.validator import validate_question
from app.core import storage
from app.core.config import get_settings
from app.core.db import commit_with_retry
from app.core.parallel import run_concurrent
from app.questions.models import Question
from app.questions.validation_models import ValidationJob

logger = logging.getLogger("conceptdna.validation")

# Same reasoning as classification_service.py's QUESTION_MAX_RETRIES — a
# local constant, not user-configurable (yet): nobody's asked for that
# granularity.
QUESTION_MAX_RETRIES = 2


def _now():
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class _QuestionMeta:
    """Plain, detached data for one question — deliberately NOT the ORM
    object. Same rule learned building classification_service.py: a worker
    thread must never touch a SQLAlchemy-managed attribute or trigger a
    fresh fetch of anything a shared session/client might race — build the
    full snapshot before any concurrency starts. Crop bytes aren't fetched
    yet at this point (see _fetch_crop below) — that fetch is itself I/O
    and run concurrently, same as the validation call, rather than
    sequentially in the main thread before any concurrency starts."""

    id: uuid.UUID
    stem_text: str
    options: list[str]
    subject: str | None
    chapter: str | None
    topic: str | None
    difficulty: str | None
    estimated_time_seconds: int | None
    source_page_image_url: str


@dataclass(frozen=True)
class _PendingValidation:
    """_QuestionMeta plus its crop's raw bytes, once fetched."""

    id: uuid.UUID
    stem_text: str
    options: list[str]
    subject: str | None
    chapter: str | None
    topic: str | None
    difficulty: str | None
    estimated_time_seconds: int | None
    crop_bytes: bytes


def select_unvalidated(db: Session, upload_id: uuid.UUID | None) -> list[Question]:
    """The single source of truth for "what still needs validating" — used
    both to size a new job and, implicitly, to make re-runs resumable.
    Eager-loads `options` for the same reason classification's does."""
    query = (
        db.query(Question)
        .options(selectinload(Question.options))
        .filter(Question.validation_confidence.is_(None))
    )
    if upload_id is not None:
        query = query.filter(Question.upload_id == upload_id)
    return query.order_by(Question.source_page_number, Question.source_question_number).all()


def _to_meta(question: Question) -> _QuestionMeta:
    return _QuestionMeta(
        id=question.id,
        stem_text=question.stem_text or "",
        options=[o.content for o in sorted(question.options, key=lambda o: o.order_index)],
        subject=question.subject,
        chapter=question.chapter,
        topic=question.topic,
        difficulty=question.difficulty,
        estimated_time_seconds=question.estimated_time_seconds,
        source_page_image_url=question.source_page_image_url,
    )


def _fetch_crop(meta: _QuestionMeta) -> bytes:
    """Runs in a worker thread — pure I/O against object storage, no ORM
    object involved, safe to run concurrently with the other metas' fetches."""
    return storage.get_bytes(meta.source_page_image_url)


def _validate_one(pending: _PendingValidation, upload_id) -> dict:
    """Runs in a worker thread. `pending` is plain data, crop bytes already
    fetched — see _PendingValidation's docstring for why."""
    result, model_used = validate_question(
        pending.crop_bytes,
        pending.stem_text,
        pending.options,
        pending.subject,
        pending.chapter,
        pending.topic,
        pending.difficulty,
        pending.estimated_time_seconds,
        upload_id=upload_id,
    )
    return {"result": result, "model_used": model_used}


def apply_validation_result(question: Question, result, model_used: str) -> None:
    """Writes one question's validation outcome onto the (already-loaded)
    ORM object — does not commit. Shared by run_validation_job and any
    targeted/scoped caller (e.g. a backfill script validating only specific
    pages) so both go through identical scoring + persistence logic."""
    scored = score_validation(result)
    question.validation_confidence = scored.score
    question.confidence_score = compute_overall_confidence(
        question.extraction_confidence,
        question.classification_confidence,
        question.validation_confidence,
        question.answer_key_confidence,
    )
    extra = dict(question.extra or {})
    extra["validation"] = {
        "model": model_used,
        "model_confidence": result.model_confidence,
        "is_complete": result.is_complete,
        "all_options_present": result.all_options_present,
        "missing_text_detected": result.missing_text_detected,
        "numbering_correct": result.numbering_correct,
        "text_matches_image": result.text_matches_image,
        "question_notes": result.question_notes,
        "subject_correct": result.subject_correct,
        "chapter_correct": result.chapter_correct,
        "topic_correct": result.topic_correct,
        "difficulty_reasonable": result.difficulty_reasonable,
        "estimated_time_reasonable": result.estimated_time_reasonable,
        "classification_notes": result.classification_notes,
        "references_figure": result.references_figure,
        "figure_attached": result.figure_attached,
        "crop_contains_correct_figure": result.crop_contains_correct_figure,
        "diagram_notes": result.diagram_notes,
        "confidence_reasons": scored.reasons,
        "needs_priority_review": scored.needs_priority_review,
    }
    # Same top-level flag classification_service.py updates — the review
    # UI's "Priority" badge reflects whichever stage found the worst
    # problem, not just extraction's original finding.
    extra["needs_priority_review"] = (question.confidence_score or 0) < REVIEW_PRIORITY_THRESHOLD
    question.extra = extra


def run_validation_job(db: Session, job: ValidationJob) -> dict:
    """Runs one ValidationJob to completion.

    Call with a fresh, single-threaded SessionLocal() — same pattern as
    extract_upload/run_classification_job. Progress commits after every
    question, so it's visible via the admin API while still running.
    """
    settings = get_settings()

    job.status = "running"
    job.started_at = _now()
    commit_with_retry(db)

    questions = select_unvalidated(db, job.upload_id)
    job.questions_total = len(questions)
    commit_with_retry(db)

    # Snapshot everything workers need as plain data, then fetch each
    # question's crop bytes concurrently (this used to be a sequential
    # storage.get_bytes() per question in the main thread — pure I/O wait
    # with no AI call happening yet — before any validation could start).
    by_id = {q.id: q for q in questions}
    metas = [_to_meta(q) for q in questions]

    done = 0
    retried = 0
    failed: list[dict] = []

    crop_bytes_by_id: dict[uuid.UUID, bytes] = {}
    for r in run_concurrent(
        metas,
        _fetch_crop,
        max_workers=settings.ai_pipeline_max_workers,
        max_retries=QUESTION_MAX_RETRIES,
    ):
        if r.ok:
            crop_bytes_by_id[r.item.id] = r.result
        else:
            failed.append(
                {
                    "question_id": str(r.item.id),
                    "error": f"{type(r.error).__name__}: {r.error}",
                    "attempts": r.attempts,
                }
            )
            logger.error(
                "Question %s crop fetch failed after %s attempt(s): %s",
                r.item.id, r.attempts, r.error,
            )
            if r.attempts > 1:
                retried += 1
            job.failed_questions = failed
            job.last_progress_at = _now()
            commit_with_retry(db)

    pending = [
        _PendingValidation(
            id=m.id, stem_text=m.stem_text, options=m.options, subject=m.subject,
            chapter=m.chapter, topic=m.topic, difficulty=m.difficulty,
            estimated_time_seconds=m.estimated_time_seconds, crop_bytes=crop_bytes_by_id[m.id],
        )
        for m in metas
        if m.id in crop_bytes_by_id
    ]

    upload_id = job.upload_id

    for r in run_concurrent(
        pending,
        lambda pq: _validate_one(pq, upload_id),
        max_workers=settings.ai_pipeline_max_workers,
        max_retries=QUESTION_MAX_RETRIES,
    ):
        pending_q = r.item
        question = by_id[pending_q.id]
        if r.ok:
            apply_validation_result(question, r.result["result"], r.result["model_used"])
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
                "Question %s validation failed after %s attempt(s): %s",
                pending_q.id, r.attempts, r.error,
            )

        if r.attempts > 1:
            retried += 1

        job.questions_done = done
        job.questions_retried = retried
        job.failed_questions = failed
        job.last_progress_at = _now()
        commit_with_retry(db)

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
    commit_with_retry(db)

    return {
        "job_id": str(job.id),
        "questions_total": len(questions),
        "questions_done": done,
        "questions_failed": len(failed),
        "questions_retried": retried,
    }
