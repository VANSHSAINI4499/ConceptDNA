"""Independent-verification orchestration: selects already-answer-keyed
questions not yet verified, independently re-solves + deterministically
checks + (when needed) AI-verifies each concurrently (app/core/parallel.py
— the same executor every other stage uses), and persists results.

Idempotent and resumable by construction: a question is only ever selected
when verification_status is 'unverified' or 'failed', so a question already
verified is never reprocessed, and a job interrupted partway through picks
up exactly where it left off — same reasoning as answer_key_service.py.

The existing answer key (`Option.is_correct`, `extra["answer_key"]`) is
treated as UNTRUSTED reference data throughout: the solver never sees it
(see app/ai_pipeline/solver.py's docstring), and a confident, internally-
consistent independent result that DISAGREES with it is never silently
auto-applied — see decide_verification_outcome's decision table, the exact
mechanism that would have caught the real Kc bug (Memory.md).
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy.orm import Session, selectinload

from app.ai_pipeline.deterministic_verifier import DeterministicCheckResult, verify_deterministic
from app.ai_pipeline.prompts import SOLVER_PROMPT_VERSION, VERIFIER_PROMPT_VERSION
from app.ai_pipeline.schemas import SolverResult, VerifierResult
from app.ai_pipeline.solver import solve_question
from app.ai_pipeline.verifier import verify_solution
from app.core import storage
from app.core.config import get_settings
from app.core.db import commit_with_retry
from app.core.parallel import run_concurrent
from app.questions.models import Question
from app.questions.verification_models import VerificationJob

logger = logging.getLogger("conceptdna.verification")

# Bumped whenever the solver/verifier prompts or decision logic change
# meaningfully — lets a future engine version selectively reprocess only
# questions verified by an older version (Question.verification_version).
# v2: solver/verifier now use temperature=0 + a fixed seed (best-effort
# reproducibility, not a guarantee — see app/ai_pipeline/solver.py) and
# cross-run solver disagreement on a FORCE_REVERIFY is now handled
# explicitly (decide_verification_outcome's prior_solver_selected_option_order_index).
VERIFICATION_ENGINE_VERSION = "integrity-v2"

# Same reasoning as every other stage's QUESTION_MAX_RETRIES — a local
# constant, not user-configurable (yet).
QUESTION_MAX_RETRIES = 2

# Retries the AI-verifier call ONLY, without recomputing an already-
# successful solver result. Separate from QUESTION_MAX_RETRIES (which is
# run_concurrent's outer, whole-_verify_one retry — the last-resort
# fallback if a question keeps failing even after this inner retry is
# exhausted, so existing retry/fallback behavior at that outer layer is
# unchanged). See _call_verifier_with_retry.
VERIFIER_MAX_RETRIES = 2


def _now():
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class _QuestionMeta:
    """Plain, detached data for one question — same rule as every other
    stage's *_service.py: a worker thread must never touch a
    SQLAlchemy-managed attribute."""

    id: uuid.UUID
    stem_text: str
    options: list[str]
    question_type: str
    subject: str | None
    chapter: str | None
    topic: str | None
    source_page_image_url: str
    existing_correct_option_order_index: int | None
    # Only set on a FORCE_REVERIFY of a question that already has a stored
    # solver result — see decide_verification_outcome's docstring.
    prior_solver_selected_option_order_index: int | None = None


@dataclass(frozen=True)
class _PendingVerification:
    id: uuid.UUID
    stem_text: str
    options: list[str]
    question_type: str
    subject: str | None
    chapter: str | None
    topic: str | None
    existing_correct_option_order_index: int | None
    crop_bytes: bytes
    prior_solver_selected_option_order_index: int | None = None


@dataclass
class VerificationOutcome:
    status: str  # "verified" | "needs_review" | "failed"
    canonical_option_order_index: int | None
    reason: str
    confidence: float | None


def select_unverified(
    db: Session,
    upload_id: uuid.UUID | None,
    *,
    force_reverify: bool = False,
    question_ids: list[uuid.UUID] | None = None,
) -> list[Question]:
    """The single source of truth for "what gets (re-)verified this run".

    Normal mode (force_reverify=False, the default and the only mode used
    by auto-chaining/the plain admin trigger): a question must already
    have an answer key and not already be verified — 'verified'/
    'needs_review' rows are NEVER reselected here, so a question that
    already has a result is left alone on a normal rerun, exactly per
    "only an explicit FORCE_REVERIFY operation should run the solver
    again". 'failed' rows ARE reselected, so a normal rerun still retries
    those.

    force_reverify=True REQUIRES a non-empty `question_ids` — raises
    ValueError otherwise. This is enforced here, not just documented,
    specifically so there is no code path that can accidentally
    mass-reverify the whole bank (or a whole upload) just by flipping one
    flag — a deliberate re-run always names exactly which questions.
    """
    if force_reverify:
        if not question_ids:
            raise ValueError("force_reverify=True requires a non-empty question_ids list.")
        query = (
            db.query(Question)
            .options(selectinload(Question.options))
            .filter(Question.id.in_(question_ids))
        )
    else:
        query = (
            db.query(Question)
            .options(selectinload(Question.options))
            .filter(
                Question.answer_key_confidence.is_not(None),
                Question.verification_status.in_(["unverified", "failed"]),
            )
        )
    if upload_id is not None:
        query = query.filter(Question.upload_id == upload_id)
    return query.order_by(Question.source_page_number, Question.source_question_number).all()


def _existing_correct_index(question: Question) -> int | None:
    ordered = sorted(question.options, key=lambda o: o.order_index)
    for i, o in enumerate(ordered):
        if o.is_correct:
            return i
    return None


def _prior_solver_selection(question: Question) -> int | None:
    """Reads back a previously-stored solver pick from extra["verification"],
    if any — the cross-run-disagreement signal for a FORCE_REVERIFY (see
    decide_verification_outcome). None for a question with no prior
    verification result at all."""
    extra = question.extra or {}
    verification = extra.get("verification") or {}
    solver = verification.get("solver") or {}
    return solver.get("selected_option_order_index")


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
        existing_correct_option_order_index=_existing_correct_index(question),
        prior_solver_selected_option_order_index=_prior_solver_selection(question),
    )


def _fetch_crop(meta: _QuestionMeta) -> bytes:
    return storage.get_bytes(meta.source_page_image_url)


def decide_verification_outcome(
    *,
    solver_result: SolverResult | None,
    deterministic_result: DeterministicCheckResult | None,
    verifier_result: VerifierResult | None,
    verifier_skipped: bool,
    existing_correct_option_order_index: int | None,
    prior_solver_selected_option_order_index: int | None = None,
) -> VerificationOutcome:
    """Pure decision logic — no DB, no AI calls, fully unit-testable. This
    is the exact mechanism that fixes the real Kc bug: a confident,
    internally-consistent independent result that DISAGREES with the
    existing stored answer is reported as needs_review, never silently
    treated as verified just because the pipeline itself was confident.

    `prior_solver_selected_option_order_index` is optional and only ever
    populated on an explicit FORCE_REVERIFY of a question that already has
    a stored solver result (see run_verification_job / select_unverified)
    — it is never set on a question's first-ever verification, so this
    parameter changes nothing about the common single-run path (default
    None preserves every existing behavior exactly). When set and it
    disagrees with THIS run's solver pick, that cross-run disagreement is
    never silently resolved by picking either run: deterministic proof (if
    it independently and unambiguously settles the answer) is used as the
    canonical answer instead of trusting either solver run; otherwise the
    result is needs_review. See Memory.md's solver-stability investigation
    for why disagreement across runs needs its own handling distinct from
    a single run's own internal (solver-vs-stored-key) disagreement.
    """
    if solver_result is None or solver_result.status == "NEEDS_REVIEW":
        return VerificationOutcome(
            status="needs_review",
            canonical_option_order_index=None,
            reason=(solver_result.ambiguity_notes if solver_result and solver_result.ambiguity_notes
                    else "The independent solver could not confidently solve this question."),
            confidence=solver_result.confidence if solver_result else None,
        )

    solver_disagrees_with_prior = (
        prior_solver_selected_option_order_index is not None
        and prior_solver_selected_option_order_index != solver_result.selected_option_order_index
    )
    deterministic_settled = (
        deterministic_result is not None
        and deterministic_result.checked
        and deterministic_result.matched_option_order_index is not None
    )
    if solver_disagrees_with_prior and not deterministic_settled:
        return VerificationOutcome(
            status="needs_review", canonical_option_order_index=None,
            reason=(
                f"Independent solver disagreed across runs (previously selected option index "
                f"{prior_solver_selected_option_order_index}, this run selected "
                f"{solver_result.selected_option_order_index}) and no deterministic proof settled it — "
                f"never auto-resolved, flagged for Admin."
            ),
            confidence=None,
        )

    if verifier_result is not None:
        if verifier_result.verdict == "FAILED":
            return VerificationOutcome(
                status="failed", canonical_option_order_index=None,
                reason=verifier_result.reason, confidence=verifier_result.confidence,
            )
        if verifier_result.verdict == "NEEDS_REVIEW":
            return VerificationOutcome(
                status="needs_review", canonical_option_order_index=None,
                reason=verifier_result.reason, confidence=verifier_result.confidence,
            )
        # verdict == "VERIFIED" — but never trust the verdict word alone;
        # a self-contradictory response (VERIFIED with a False sub-field)
        # downgrades to needs_review rather than being taken on faith. This
        # is the "don't rubber-stamp" principle enforced in code, not just
        # in the prompt.
        if not (verifier_result.reasoning_valid and verifier_result.answer_valid
                and verifier_result.selected_option_valid):
            return VerificationOutcome(
                status="needs_review", canonical_option_order_index=None,
                reason=f"Verifier returned VERIFIED but with an inconsistent sub-field — treating as "
                       f"needs_review. Verifier reason: {verifier_result.reason}",
                confidence=verifier_result.confidence,
            )

    # Either the verifier confirmed VERIFIED (and was internally
    # consistent), or it was skipped because deterministic proof + high
    # solver confidence already settled it (verifier_skipped=True).
    # Exception: a cross-run solver disagreement that deterministic proof
    # resolved uses THAT proof as canonical, not either solver run's own
    # (unproven, possibly-wrong) pick.
    if solver_disagrees_with_prior and deterministic_settled:
        canonical = deterministic_result.matched_option_order_index
    else:
        canonical = solver_result.selected_option_order_index
    confidence = verifier_result.confidence if verifier_result is not None else solver_result.confidence

    if existing_correct_option_order_index is None:
        return VerificationOutcome(
            status="needs_review", canonical_option_order_index=canonical,
            reason="No option is currently marked correct to compare against.", confidence=confidence,
        )

    if canonical == existing_correct_option_order_index:
        return VerificationOutcome(
            status="verified", canonical_option_order_index=canonical,
            reason="Independently verified answer matches the stored answer.", confidence=confidence,
        )

    return VerificationOutcome(
        status="needs_review", canonical_option_order_index=canonical,
        reason=f"Independently verified answer (option index {canonical}) differs from the stored answer "
               f"(option index {existing_correct_option_order_index}) — flagged for Admin, not auto-applied.",
        confidence=confidence,
    )


def _call_verifier_with_retry(
    pending: _PendingVerification, solver_result: SolverResult, deterministic_result: DeterministicCheckResult,
    upload_id,
) -> tuple[VerifierResult, str, int]:
    """Retries ONLY the AI-verifier call on failure — `solver_result` is a
    plain, already-computed value passed in, never recomputed here. This is
    the fix for a real inefficiency found during the first sample audit:
    previously, a transient verifier failure (e.g. a 503 from an overloaded
    model) caused run_concurrent's OUTER retry to re-run the entire
    _verify_one, silently re-paying for an already-succeeded solver call.
    Returns (result, model, attempts) — attempts is 1 on the common
    first-try-succeeds path, purely for telemetry.

    If every local attempt fails, the last exception is re-raised — the
    existing outer run_concurrent retry (QUESTION_MAX_RETRIES) is still the
    final safety net, unchanged; this only shields the solver from being
    redone in the common transient-failure case, not from a truly
    persistent one.

    Only retries a TRANSIENT failure locally (see
    app/ai_pipeline/quota_guard.classify_error) — a QUOTA or PERMANENT
    failure is never worth retrying in place (quota won't recover in the
    next second; a permanent/schema failure will just fail the same way
    again), so those raise immediately instead of burning the remaining
    local attempts for nothing.
    """
    from app.ai_pipeline.quota_guard import classify_error

    last_exc: Exception | None = None
    for attempt in range(1, VERIFIER_MAX_RETRIES + 2):
        try:
            verifier_result, verifier_model = verify_solution(
                pending.crop_bytes, pending.stem_text, pending.options, pending.question_type, solver_result,
                deterministic_matched_option_order_index=deterministic_result.matched_option_order_index,
                deterministic_checked=deterministic_result.checked,
                upload_id=upload_id,
            )
            return verifier_result, verifier_model, attempt
        except Exception as exc:
            last_exc = exc
            category = classify_error(exc)
            logger.warning(
                "Verifier attempt %d/%d failed for question %s (solver result preserved, not "
                "recomputed) [%s]: %s", attempt, VERIFIER_MAX_RETRIES + 1, pending.id, category, exc,
            )
            if category != "transient":
                raise
    raise last_exc


def _verify_one(pending: _PendingVerification, upload_id) -> dict:
    """Runs in a worker thread. Solver always runs once; deterministic
    check always attempted when the solver succeeded; the AI verifier is
    skipped only when deterministic proof + high solver confidence already
    settle it (see app/core/config.py's verification_verifier_skip_threshold).
    A verifier failure retries only the verifier (see
    _call_verifier_with_retry) — the solver's result above is never
    recomputed for a verifier-side problem."""
    settings = get_settings()

    solver_result, solver_model = solve_question(
        pending.crop_bytes, pending.stem_text, pending.options, pending.question_type,
        pending.subject, pending.chapter, pending.topic, upload_id=upload_id,
    )

    if solver_result.status == "NEEDS_REVIEW":
        return {
            "solver_result": solver_result, "solver_model": solver_model,
            "deterministic_result": None, "verifier_result": None, "verifier_model": None,
            "verifier_skipped": False, "verifier_attempts": 0,
        }

    indexed_options = list(enumerate(pending.options))
    deterministic_result = verify_deterministic(solver_result.derived_answer, indexed_options)

    skip_verifier = (
        deterministic_result.checked
        and deterministic_result.matched_option_order_index == solver_result.selected_option_order_index
        and solver_result.confidence >= settings.verification_verifier_skip_threshold
    )

    verifier_result = None
    verifier_model = None
    verifier_attempts = 0
    if not skip_verifier:
        verifier_result, verifier_model, verifier_attempts = _call_verifier_with_retry(
            pending, solver_result, deterministic_result, upload_id
        )

    return {
        "solver_result": solver_result, "solver_model": solver_model,
        "deterministic_result": deterministic_result,
        "verifier_result": verifier_result, "verifier_model": verifier_model,
        "verifier_skipped": skip_verifier, "verifier_attempts": verifier_attempts,
    }


def apply_verification_result(
    question: Question, outcome: VerificationOutcome, pieces: dict, job_id: uuid.UUID
) -> None:
    """Writes one question's verification outcome onto the (already-loaded)
    ORM object — does not commit.

    Only ever overwrites Option.is_correct when the outcome is 'verified'
    AND the question is still pending_review (nothing public-facing yet —
    the raw, untrusted answer-key-stage guess is being replaced by the
    properly independently-confirmed canonical pick). A 'needs_review'
    disagreement with an already-approved question's stored answer is
    NEVER auto-applied here, matching "DO NOT silently overwrite the old
    answer" — it is only ever flagged."""
    solver_result: SolverResult | None = pieces.get("solver_result")
    solver_model = pieces.get("solver_model")
    deterministic_result: DeterministicCheckResult | None = pieces.get("deterministic_result")
    verifier_result: VerifierResult | None = pieces.get("verifier_result")
    verifier_model = pieces.get("verifier_model")
    verifier_skipped = pieces.get("verifier_skipped", False)

    question.verification_status = outcome.status
    question.verification_confidence = outcome.confidence
    question.verification_version = VERIFICATION_ENGINE_VERSION
    question.verified_at = _now()

    if (
        outcome.status == "verified"
        and question.status == "pending_review"
        and outcome.canonical_option_order_index is not None
    ):
        ordered_options = sorted(question.options, key=lambda o: o.order_index)
        if 0 <= outcome.canonical_option_order_index < len(ordered_options):
            canonical_option = ordered_options[outcome.canonical_option_order_index]
            for opt in question.options:
                opt.is_correct = opt.id == canonical_option.id

    extra = dict(question.extra or {})
    extra["verification"] = {
        "status": outcome.status,
        "reason": outcome.reason,
        "confidence": outcome.confidence,
        "canonical_option_order_index": outcome.canonical_option_order_index,
        "verification_version": VERIFICATION_ENGINE_VERSION,
        "verification_job_id": str(job_id),
        "solver": (
            {
                "model": solver_model,
                "prompt_version": SOLVER_PROMPT_VERSION,
                "derived_answer": solver_result.derived_answer,
                "selected_option_order_index": solver_result.selected_option_order_index,
                "reasoning": solver_result.reasoning,
                "confidence": solver_result.confidence,
                "status": solver_result.status,
                "ambiguity_notes": solver_result.ambiguity_notes,
                "timestamp": _now().isoformat(),
            }
            if solver_result is not None else None
        ),
        "deterministic": (
            {
                "checked": deterministic_result.checked,
                "method": deterministic_result.method,
                "matched_option_order_index": deterministic_result.matched_option_order_index,
                "unparseable_option_order_indices": deterministic_result.unparseable_option_order_indices,
            }
            if deterministic_result is not None else None
        ),
        "verifier_skipped": verifier_skipped,
        "verifier_attempts": pieces.get("verifier_attempts", 0),
        "verifier": (
            {
                "model": verifier_model,
                "prompt_version": VERIFIER_PROMPT_VERSION,
                "verdict": verifier_result.verdict,
                "reasoning_valid": verifier_result.reasoning_valid,
                "answer_valid": verifier_result.answer_valid,
                "selected_option_valid": verifier_result.selected_option_valid,
                "confidence": verifier_result.confidence,
                "reason": verifier_result.reason,
                "derived_answer": verifier_result.derived_answer,
                "timestamp": _now().isoformat(),
            }
            if verifier_result is not None else None
        ),
    }
    question.extra = extra


def run_verification_job(db: Session, job: VerificationJob) -> dict:
    """Runs one VerificationJob to completion. Call with a fresh,
    single-threaded SessionLocal() — same pattern as every other
    run_*_job. Progress commits after every question."""
    settings = get_settings()

    job.status = "running"
    job.started_at = _now()
    commit_with_retry(db)

    force_reverify = job.force_reverify
    question_ids = (
        [uuid.UUID(qid) for qid in job.question_ids] if force_reverify and job.question_ids else None
    )
    questions = select_unverified(db, job.upload_id, force_reverify=force_reverify, question_ids=question_ids)
    job.questions_total = len(questions)
    commit_with_retry(db)

    by_id = {q.id: q for q in questions}
    metas = [_to_meta(q) for q in questions]

    done = 0
    retried = 0
    failed: list[dict] = []

    crop_bytes_by_id: dict[uuid.UUID, bytes] = {}
    for r in run_concurrent(
        metas, _fetch_crop, max_workers=settings.ai_pipeline_max_workers, max_retries=QUESTION_MAX_RETRIES,
    ):
        if r.ok:
            crop_bytes_by_id[r.item.id] = r.result
        else:
            failed.append(
                {"question_id": str(r.item.id), "error": f"{type(r.error).__name__}: {r.error}", "attempts": r.attempts}
            )
            logger.error("Question %s crop fetch failed after %s attempt(s): %s", r.item.id, r.attempts, r.error)
            if r.attempts > 1:
                retried += 1
            job.failed_questions = failed
            job.last_progress_at = _now()
            commit_with_retry(db)

    pending = [
        _PendingVerification(
            id=m.id, stem_text=m.stem_text, options=m.options, question_type=m.question_type,
            subject=m.subject, chapter=m.chapter, topic=m.topic,
            existing_correct_option_order_index=m.existing_correct_option_order_index,
            crop_bytes=crop_bytes_by_id[m.id],
            prior_solver_selected_option_order_index=m.prior_solver_selected_option_order_index,
        )
        for m in metas
        if m.id in crop_bytes_by_id
    ]

    upload_id = job.upload_id

    for r in run_concurrent(
        pending, lambda pq: _verify_one(pq, upload_id),
        max_workers=settings.ai_pipeline_max_workers, max_retries=QUESTION_MAX_RETRIES,
    ):
        pending_q = r.item
        question = by_id[pending_q.id]
        if r.ok:
            try:
                outcome = decide_verification_outcome(
                    solver_result=r.result["solver_result"],
                    deterministic_result=r.result["deterministic_result"],
                    verifier_result=r.result["verifier_result"],
                    verifier_skipped=r.result["verifier_skipped"],
                    existing_correct_option_order_index=pending_q.existing_correct_option_order_index,
                    prior_solver_selected_option_order_index=pending_q.prior_solver_selected_option_order_index,
                )
                apply_verification_result(question, outcome, r.result, job.id)
                done += 1
            except Exception as exc:
                failed.append({"question_id": str(pending_q.id), "error": str(exc), "attempts": r.attempts})
                logger.error("Question %s verification application failed: %s", pending_q.id, exc)
        else:
            failed.append(
                {"question_id": str(pending_q.id), "error": f"{type(r.error).__name__}: {r.error}", "attempts": r.attempts}
            )
            logger.error(
                "Question %s verification failed after %s attempt(s): %s", pending_q.id, r.attempts, r.error,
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
        job.status = "failed"
        job.error_message = f"{len(failed)}/{len(questions)} question(s) failed after retries — see failed_questions."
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
