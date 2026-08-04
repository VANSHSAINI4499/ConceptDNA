"""Answer-key-generation orchestration: selects already-extracted (and
usually already-classified) questions with no answer-key result yet,
determines the correct option concurrently (app/core/parallel.py — the same
executor every other stage uses), and persists results.

Idempotent and resumable by construction: a question is only ever selected
when `answer_key_confidence IS NULL`, so a question that's already been
answered is never reprocessed, and a job interrupted partway through picks
up exactly where it left off — same reasoning as validation_service.py.
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy.orm import Session, selectinload

from app.ai_pipeline.answer_key import generate_answer_key
from app.ai_pipeline.confidence import REVIEW_PRIORITY_THRESHOLD, compute_overall_confidence, score_answer_key
from app.core import storage
from app.core.config import get_settings
from app.core.db import commit_with_retry
from app.core.parallel import run_concurrent
from app.questions.answer_key_models import AnswerKeyJob
from app.questions.models import Question

logger = logging.getLogger("conceptdna.answer_key")

# Same reasoning as validation_service.py's QUESTION_MAX_RETRIES — a local
# constant, not user-configurable (yet): nobody's asked for that granularity.
QUESTION_MAX_RETRIES = 2


def _now():
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class _QuestionMeta:
    """Plain, detached data for one question — deliberately NOT the ORM
    object. Same rule learned building classification_service.py/
    validation_service.py: a worker thread must never touch a
    SQLAlchemy-managed attribute or trigger a fresh fetch of anything a
    shared session/client might race — build the full snapshot before any
    concurrency starts. Crop bytes aren't fetched yet at this point (see
    _fetch_crop below) — that fetch is itself I/O and run concurrently,
    same as the generation call, rather than sequentially in the main
    thread before any concurrency starts."""

    id: uuid.UUID
    stem_text: str
    options: list[str]
    question_type: str
    subject: str | None
    chapter: str | None
    topic: str | None
    source_page_image_url: str


@dataclass(frozen=True)
class _PendingAnswerKey:
    """_QuestionMeta plus its crop's raw bytes, once fetched."""

    id: uuid.UUID
    stem_text: str
    options: list[str]
    question_type: str
    subject: str | None
    chapter: str | None
    topic: str | None
    crop_bytes: bytes


def select_unanswered(db: Session, upload_id: uuid.UUID | None) -> list[Question]:
    """The single source of truth for "what still needs an answer key" —
    used both to size a new job and, implicitly, to make re-runs resumable.
    Eager-loads `options` for the same reason classification's/validation's do."""
    query = (
        db.query(Question)
        .options(selectinload(Question.options))
        .filter(Question.answer_key_confidence.is_(None))
    )
    if upload_id is not None:
        query = query.filter(Question.upload_id == upload_id)
    return query.order_by(Question.source_page_number, Question.source_question_number).all()


def _to_meta(question: Question) -> _QuestionMeta:
    return _QuestionMeta(
        id=question.id,
        stem_text=question.stem_text or "",
        options=[o.content for o in sorted(question.options, key=lambda o: o.order_index)],
        question_type=question.question_type,
        subject=question.subject,
        chapter=question.chapter,
        topic=question.topic,
        source_page_image_url=question.source_page_image_url,
    )


def _fetch_crop(meta: _QuestionMeta) -> bytes:
    """Runs in a worker thread — pure I/O against object storage, no ORM
    object involved, safe to run concurrently with the other metas' fetches
    (and, in practice, overlapping with earlier questions' generation calls
    once those start)."""
    return storage.get_bytes(meta.source_page_image_url)


def _generate_one(pending: _PendingAnswerKey, upload_id) -> dict:
    """Runs in a worker thread. `pending` is plain data, crop bytes already
    fetched — see _PendingAnswerKey's docstring for why."""
    result, model_used = generate_answer_key(
        pending.crop_bytes,
        pending.stem_text,
        pending.options,
        pending.question_type,
        pending.subject,
        pending.chapter,
        pending.topic,
        upload_id=upload_id,
    )
    return {"result": result, "model_used": model_used}


def apply_answer_key_result(question: Question, result, model_used: str) -> None:
    """Writes one question's answer-key outcome onto the (already-loaded)
    ORM object — does not commit. Marks exactly one Option.is_correct=True
    (matching correct_option_order_index) and every sibling False, so the
    existing approve_question invariant ("must have a correct option
    marked") is satisfied by this stage rather than requiring a human to
    have already done it. Shared by run_answer_key_job and any targeted/
    scoped caller so both go through identical scoring + persistence logic."""
    scored = score_answer_key(result)
    question.answer_key_confidence = scored.score
    question.confidence_score = compute_overall_confidence(
        question.extraction_confidence,
        question.classification_confidence,
        question.validation_confidence,
        question.answer_key_confidence,
    )

    # Resolve by POSITION in the same sorted order the model was actually
    # shown (_to_pending/answer_key_user_prompt both build the options list
    # via `sorted(question.options, key=lambda o: o.order_index)` then
    # 0-based `enumerate()` it into the prompt) — not by a raw
    # order_index-value lookup. The real baseline's stored order_index
    # values start at 1, not 0 (confirmed: all 180 questions), so a
    # dict-keyed lookup either raises (model picks position 0) or silently
    # resolves to the wrong, off-by-one option (model picks position 1-3) —
    # positional indexing into the sorted list is correct regardless of
    # what the underlying order_index values happen to be.
    ordered_options = sorted(question.options, key=lambda o: o.order_index)
    if not 0 <= result.correct_option_order_index < len(ordered_options):
        raise ValueError(
            f"Model returned correct_option_order_index={result.correct_option_order_index}, "
            f"out of range for {len(ordered_options)} option(s)."
        )
    correct_option = ordered_options[result.correct_option_order_index]
    for opt in question.options:
        opt.is_correct = opt.id == correct_option.id

    extra = dict(question.extra or {})
    extra["answer_key"] = {
        "model": model_used,
        "model_confidence": result.model_confidence,
        "correct_option_order_index": result.correct_option_order_index,
        "is_ambiguous": result.is_ambiguous,
        "explanation": result.explanation,
        "reasoning": result.reasoning,
        "confidence_reasons": scored.reasons,
        "needs_priority_review": scored.needs_priority_review,
    }
    # Same top-level flag classification_service.py/validation_service.py
    # update — the review UI's "Priority" badge reflects whichever stage
    # found the worst problem, not just extraction's original finding.
    extra["needs_priority_review"] = (question.confidence_score or 0) < REVIEW_PRIORITY_THRESHOLD
    question.extra = extra


def run_answer_key_job(db: Session, job: AnswerKeyJob) -> dict:
    """Runs one AnswerKeyJob to completion.

    Call with a fresh, single-threaded SessionLocal() — same pattern as
    extract_upload/run_classification_job/run_validation_job. Progress
    commits after every question, so it's visible via the admin API while
    still running.
    """
    settings = get_settings()

    job.status = "running"
    job.started_at = _now()
    commit_with_retry(db)

    questions = select_unanswered(db, job.upload_id)
    job.questions_total = len(questions)
    commit_with_retry(db)

    # Snapshot everything workers need as plain data, then fetch each
    # question's crop bytes concurrently (this used to be a sequential
    # storage.get_bytes() per question in the main thread — pure I/O wait
    # with no AI call happening yet — before any generation could start; for
    # a few hundred questions that was tens of seconds of dead time up
    # front, and a single failed fetch used to crash the whole job rather
    # than being isolated to that one question).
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
        _PendingAnswerKey(
            id=m.id, stem_text=m.stem_text, options=m.options, question_type=m.question_type,
            subject=m.subject, chapter=m.chapter, topic=m.topic, crop_bytes=crop_bytes_by_id[m.id],
        )
        for m in metas
        if m.id in crop_bytes_by_id
    ]

    upload_id = job.upload_id

    for r in run_concurrent(
        pending,
        lambda pq: _generate_one(pq, upload_id),
        max_workers=settings.ai_pipeline_max_workers,
        max_retries=QUESTION_MAX_RETRIES,
    ):
        pending_q = r.item
        question = by_id[pending_q.id]
        if r.ok:
            try:
                apply_answer_key_result(question, r.result["result"], r.result["model_used"])
                done += 1
            except ValueError as exc:
                failed.append(
                    {"question_id": str(pending_q.id), "error": str(exc), "attempts": r.attempts}
                )
                logger.error("Question %s answer-key application failed: %s", pending_q.id, exc)
        else:
            failed.append(
                {
                    "question_id": str(pending_q.id),
                    "error": f"{type(r.error).__name__}: {r.error}",
                    "attempts": r.attempts,
                }
            )
            logger.error(
                "Question %s answer-key generation failed after %s attempt(s): %s",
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
