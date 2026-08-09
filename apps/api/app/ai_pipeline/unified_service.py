"""Unified-AI-processing orchestration: selects already-extracted questions
with no classification yet, classifies + answers + self-validates them in
ONE call per question (app/ai_pipeline/unified.py) instead of three
separate calls, and persists results — replacing classification_service.py
+ answer_key_service.py + validation_service.py's normal run path.

Idempotent and resumable by construction: a question is only ever selected
when `subject IS NULL` (classification is always produced by this stage,
so it's the same idempotency anchor classification's own job used before
it) — same reasoning as every other stage's *_service.py.

Confidence-gated second validation (kept as a REAL independent pass, not
folded permanently into self-critique): a model checking its own
just-generated answer in the same call lacks the "fresh eyes" of an
independent pass, so any question whose overall confidence lands below
settings.unified_second_validation_threshold gets re-checked by the
existing, unmodified validate_question()/apply_validation_result()
(validator.py/validation_service.py) — reusing the crop bytes already
fetched for the unified call, no extra I/O beyond the one extra AI call.
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy.orm import Session, selectinload

from app.ai_pipeline.confidence import REVIEW_PRIORITY_THRESHOLD, compute_overall_confidence, score_answer_key
from app.ai_pipeline.unified import generate_unified_result
from app.ai_pipeline.validation_service import apply_validation_result
from app.ai_pipeline.validator import validate_question
from app.core import storage
from app.core.config import get_settings
from app.core.db import commit_with_retry
from app.core.parallel import run_concurrent
from app.questions.models import Question
from app.questions.unified_ai_models import UnifiedAIJob

logger = logging.getLogger("conceptdna.unified")

# Same reasoning as every other stage's QUESTION_MAX_RETRIES — a local
# constant, not user-configurable (yet): nobody's asked for that granularity.
QUESTION_MAX_RETRIES = 2


def _now():
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class _QuestionMeta:
    """Plain, detached data for one question — deliberately NOT the ORM
    object. Same rule every other stage's service learned: a worker thread
    must never touch a SQLAlchemy-managed attribute. Crop bytes aren't
    fetched yet at this point — that fetch is itself I/O and run
    concurrently, same as the generation call."""

    id: uuid.UUID
    stem_text: str
    options: list[str]
    question_type: str
    source_page_image_url: str


@dataclass(frozen=True)
class _PendingUnified:
    """_QuestionMeta plus its crop's raw bytes, once fetched."""

    id: uuid.UUID
    stem_text: str
    options: list[str]
    question_type: str
    crop_bytes: bytes


def select_unprocessed(db: Session, upload_id: uuid.UUID | None) -> list[Question]:
    """The single source of truth for "what still needs unified processing"
    — used both to size a new job and, implicitly, to make re-runs
    resumable. `subject IS NULL` because classification is always produced
    by this stage, same anchor classification_service.py's own selection
    used before it. Eager-loads `options` for the same reason every other
    stage's selection does."""
    query = (
        db.query(Question)
        .options(selectinload(Question.options))
        .filter(Question.subject.is_(None))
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
        source_page_image_url=question.source_page_image_url,
    )


def _fetch_crop(meta: _QuestionMeta) -> bytes:
    """Runs in a worker thread — pure I/O against object storage, no ORM
    object involved, safe to run concurrently with the other metas' fetches."""
    return storage.get_bytes(meta.source_page_image_url)


def _process_one(pending: _PendingUnified, upload_id) -> dict:
    """Runs in a worker thread. `pending` is plain data, crop bytes already
    fetched — see _PendingUnified's docstring for why. declared_topics is
    passed as None here, matching classification_service.py's own current
    behavior (it's threaded through extraction/classification's prompts
    elsewhere but neither service actually forwards a per-job value today)."""
    result, model_used = generate_unified_result(
        pending.crop_bytes,
        pending.stem_text,
        pending.options,
        pending.question_type,
        None,
        upload_id=upload_id,
    )
    return {"result": result, "model_used": model_used}


def apply_unified_result(question: Question, result, model_used: str) -> None:
    """Writes one question's classification + answer-key outcome onto the
    (already-loaded) ORM object — does not commit. Combines exactly what
    classification_service.py:apply-inline and
    answer_key_service.py:apply_answer_key_result each did, writing the
    SAME extra["classification"]/extra["answer_key"] shapes those two
    already write today — this is what lets the Admin Review UI keep
    working with zero changes. self_validation's extra["validation"] is
    written by apply_validation_result() separately (called from
    run_unified_job below, always — either with this call's own
    self-validation result, or overwritten by a real second pass)."""
    classification = result.classification
    question.subject = classification.subject
    question.chapter = classification.chapter
    question.topic = classification.topic
    question.difficulty = classification.difficulty
    question.estimated_time_seconds = classification.estimated_time_seconds
    question.classification_confidence = classification.model_confidence

    # Same position-based resolution as answer_key_service.py:
    # apply_answer_key_result — the exact fix for the real order_index
    # off-by-one bug found on AITS-11 (baseline order_index starts at 1,
    # not 0). Reused verbatim, not reimplemented.
    ordered_options = sorted(question.options, key=lambda o: o.order_index)
    answer_key = result.answer_key
    if not 0 <= answer_key.correct_option_order_index < len(ordered_options):
        raise ValueError(
            f"Model returned correct_option_order_index={answer_key.correct_option_order_index}, "
            f"out of range for {len(ordered_options)} option(s)."
        )
    correct_option = ordered_options[answer_key.correct_option_order_index]
    for opt in question.options:
        opt.is_correct = opt.id == correct_option.id

    scored_answer = score_answer_key(answer_key)
    question.answer_key_confidence = scored_answer.score

    # self_validation's own score/extra write happens via
    # apply_validation_result (see run_unified_job) so there is exactly one
    # code path that ever writes extra["validation"], whether it's this
    # call's self-check or a real independent second pass.
    question.confidence_score = compute_overall_confidence(
        question.extraction_confidence,
        question.classification_confidence,
        question.validation_confidence,
        question.answer_key_confidence,
    )

    extra = dict(question.extra or {})
    extra["classification"] = {
        "model": model_used,
        "model_confidence": classification.model_confidence,
        "uncertainty_notes": classification.uncertainty_notes,
    }
    extra["answer_key"] = {
        "model": model_used,
        "model_confidence": answer_key.model_confidence,
        "correct_option_order_index": answer_key.correct_option_order_index,
        "is_ambiguous": answer_key.is_ambiguous,
        "explanation": answer_key.explanation,
        "reasoning": answer_key.reasoning,
        "confidence_reasons": scored_answer.reasons,
        "needs_priority_review": scored_answer.needs_priority_review,
    }
    extra["needs_priority_review"] = (question.confidence_score or 0) < REVIEW_PRIORITY_THRESHOLD
    question.extra = extra


def run_unified_job(db: Session, job: UnifiedAIJob) -> dict:
    """Runs one UnifiedAIJob to completion.

    Call with a fresh, single-threaded SessionLocal() — same pattern as
    every other stage's run_*_job. Progress commits after every question,
    so it's visible via the admin API while still running.
    """
    settings = get_settings()

    job.status = "running"
    job.started_at = _now()
    commit_with_retry(db)

    questions = select_unprocessed(db, job.upload_id)
    job.questions_total = len(questions)
    commit_with_retry(db)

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
        _PendingUnified(
            id=m.id, stem_text=m.stem_text, options=m.options, question_type=m.question_type,
            crop_bytes=crop_bytes_by_id[m.id],
        )
        for m in metas
        if m.id in crop_bytes_by_id
    ]

    upload_id = job.upload_id
    threshold = settings.unified_second_validation_threshold

    for r in run_concurrent(
        pending,
        lambda pq: _process_one(pq, upload_id),
        max_workers=settings.ai_pipeline_max_workers,
        max_retries=QUESTION_MAX_RETRIES,
    ):
        pending_q = r.item
        question = by_id[pending_q.id]
        if r.ok:
            result = r.result["result"]
            model_used = r.result["model_used"]
            try:
                apply_unified_result(question, result, model_used)
                # self_validation always gets persisted — either as this
                # call's own self-check, or overwritten below by a real
                # independent second pass for low-confidence questions.
                apply_validation_result(question, result.self_validation, model_used)

                if (question.confidence_score or 0) < threshold:
                    # A REAL, separate try/except from the block above: the
                    # question's core result (classification + answer key +
                    # self-validation) is already valid and committed at
                    # this point. This second pass is a bonus quality check,
                    # not a requirement — a transient failure here (e.g. every
                    # fallback model's quota exhausted, per the incident that
                    # crashed the whole job on MS-14) must degrade to "keep
                    # the self-validation result" rather than take down the
                    # entire batch, which the bare `except ValueError` above
                    # didn't guard against (validate_question can raise
                    # google.genai.errors.ClientError, not ValueError).
                    try:
                        crop_bytes = crop_bytes_by_id[pending_q.id]
                        second_result, second_model = validate_question(
                            crop_bytes,
                            question.stem_text or "",
                            [o.content for o in sorted(question.options, key=lambda o: o.order_index)],
                            question.subject,
                            question.chapter,
                            question.topic,
                            question.difficulty,
                            question.estimated_time_seconds,
                            upload_id=upload_id,
                        )
                        apply_validation_result(question, second_result, second_model)
                        extra = dict(question.extra or {})
                        extra["validation"]["second_pass"] = True
                        question.extra = extra
                    except Exception as exc:  # noqa: BLE001 - see comment above
                        extra = dict(question.extra or {})
                        extra["validation"]["second_pass_failed"] = f"{type(exc).__name__}: {exc}"
                        question.extra = extra
                        logger.error(
                            "Question %s second-pass validation failed, keeping self-validation "
                            "result: %s", pending_q.id, exc,
                        )

                done += 1
            except ValueError as exc:
                failed.append(
                    {"question_id": str(pending_q.id), "error": str(exc), "attempts": r.attempts}
                )
                logger.error("Question %s unified-result application failed: %s", pending_q.id, exc)
        else:
            failed.append(
                {
                    "question_id": str(pending_q.id),
                    "error": f"{type(r.error).__name__}: {r.error}",
                    "attempts": r.attempts,
                }
            )
            logger.error(
                "Question %s unified processing failed after %s attempt(s): %s",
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
