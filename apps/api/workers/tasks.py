"""Celery tasks for the Admin ingestion pipeline.

Flow: stored PDF → render page → vision extraction → confidence score →
persist as pending_review. Nothing here ever publishes a question.
"""

import logging
import statistics
import uuid
from datetime import datetime, timezone

from app.auth import models as auth_models  # noqa: F401 - registers Profile for Upload.uploaded_by's FK
from app.ai_pipeline import renderer
from app.ai_pipeline.answer_key_service import run_answer_key_job
from app.ai_pipeline.classification_service import run_classification_job
from app.ai_pipeline.confidence import score_question
from app.ai_pipeline.crop_provider import CropSource, assign_question_crops
from app.ai_pipeline.extractor import (
    ExtractionQualityError,
    _validate_question_structure,
    extract_page,
    read_declared_topics,
)
from app.ai_pipeline.quality_report import build_report
from app.ai_pipeline.schemas import ExtractedQuestion
from app.core import storage
from app.core.config import get_settings
from app.core.db import SessionLocal, commit_with_retry
from app.core.jobs import reconcile_completed_extraction_job
from app.core.parallel import run_concurrent
from app.ai_pipeline.unified_service import run_unified_job
from app.ai_pipeline.validation_service import run_validation_job
from app.ai_pipeline.verification_service import run_verification_job
from app.ai_pipeline.pdf_ingest.ingestion_job_service import run_question_paper_ingestion_job
from app.questions.answer_key_models import AnswerKeyJob
from app.questions.classification_models import ClassificationJob
from app.questions.ingestion_models import ExtractionJob, Upload
from app.questions.models import Option, Question
from app.questions.source_document_models import QuestionPaperIngestionJob
from app.questions.unified_ai_models import UnifiedAIJob
from app.questions.validation_models import ValidationJob
from app.questions.verification_models import VerificationJob
from workers.celery_app import celery_app

logger = logging.getLogger("conceptdna.worker")

# A page that still fails after its own retries doesn't stop the run (see
# extract_upload) — this just bounds how many times a single page's full
# render->storage->extract cycle (including extract_page's own Gemini
# model-fallback chain, untouched) gets retried before it's recorded as
# failed. Not user-configurable (yet) — nobody's asked for that granularity.
PAGE_MAX_RETRIES = 2


def _now():
    return datetime.now(timezone.utc)


def _persist_question(
    db,
    q: ExtractedQuestion,
    *,
    upload_id,
    page_number: int,
    crop_key: str,
    crop_source: CropSource,
    model_name: str,
) -> Question:
    result = score_question(q)

    question = Question(
        question_type=q.question_type,
        stem_text=q.stem_text,
        # Rules.md: the source page-image crop is persisted for every question,
        # so a flagged extraction can be re-checked against the original.
        # Per-question crop when a crop_provider match was found (see
        # app/ai_pipeline/crop_provider.py); the full page otherwise — never
        # nothing, per Rules.md.
        source_page_image_url=crop_key,
        # confidence_score is the overall score (app/ai_pipeline/confidence.py
        # compute_overall_confidence) — extraction-only for now, since
        # classification/validation haven't run yet. Same value as
        # extraction_confidence until a later stage lowers it.
        confidence_score=result.score,
        extraction_confidence=result.score,
        # Never anything but pending_review here. Publishing is an explicit
        # Admin action in Phase 3, at any confidence score.
        status="pending_review",
        upload_id=upload_id,
        source_page_number=page_number,
        source_question_number=q.source_question_number,
        extraction_model=model_name,
        extra={
            "structured_data": q.structured_data,
            "has_figure": q.has_figure,
            "model_confidence": q.model_confidence,
            "uncertainty_notes": q.uncertainty_notes,
            "confidence_reasons": result.reasons,
            "needs_priority_review": result.needs_priority_review,
            "crop_source": crop_source,
        },
    )
    db.add(question)
    db.flush()

    for opt in q.options:
        db.add(
            Option(
                question_id=question.id,
                option_type=opt.option_type,
                content=opt.content,
                # A question paper has no answer key — the correct option is
                # designated by an Admin during review. See schemas.py.
                is_correct=False,
                order_index=opt.order_index,
                label=opt.label,
            )
        )
    return question


@celery_app.task(name="workers.tasks.health_check")
def health_check() -> dict:
    """Round-trips through the broker without touching R2 or OpenAI.

    Used to confirm a worker is actually consuming, which `celery inspect`
    alone doesn't prove — it answers over the control channel, not the queue.
    """
    return {"ok": True, "at": _now().isoformat()}


# Page 1 is conventionally the NEET paper's own instructions/cover page
# (confirmed on the real sample paper) — the only page a zero-question
# result is expected and correct, not a failure.
COVER_PAGE_NUMBER = 1


def _extract_one_page(page, upload_id: str, declared_topics: str | None) -> dict:
    """Runs in a worker thread — storage upload + vision extraction for one
    page. No DB access here: SQLAlchemy sessions aren't thread-safe, so all
    persistence happens back in the single calling thread in extract_upload,
    as each page's result comes in. extract_page's own Gemini model-fallback
    chain is untouched — this only adds the outer per-page retry.

    Raises ExtractionQualityError (not just whatever extract_page itself
    might raise) when the model's response is valid JSON but implausible —
    a page's own retry (PAGE_MAX_RETRIES via run_concurrent) only fires on
    an exception, and a confidently-empty result used to sail through as a
    normal return value. Audited on the real baseline: this was the actual
    cause of ~all missing questions, not any specific question type."""
    page_key = storage.page_image_key(upload_id, page.page_number)
    storage.put_bytes(page_key, page.png_bytes, "image/png")
    extraction, model_used = extract_page(page.png_bytes, page.page_number, declared_topics, upload_id=upload_id)

    if page.page_number != COVER_PAGE_NUMBER and len(extraction.questions) == 0:
        raise ExtractionQualityError(f"page {page.page_number}: zero questions extracted")

    for q in extraction.questions:
        reason = _validate_question_structure(q)
        if reason is not None:
            raise ExtractionQualityError(reason)

    return {"extraction": extraction, "model_used": model_used}


def _persist_page_result(db, upload_id: str, pdf_bytes: bytes, page, extraction, model_used: str, settings) -> int:
    """Assigns crops and persists every question from one page's extraction
    result. Shared by the main per-page loop and the suspicious-page retry
    pass in extract_upload below, so both go through identical
    crop-assignment + persistence logic. Returns how many questions were
    persisted for this page."""
    question_crops = assign_question_crops(
        pdf_bytes,
        page.page_number,
        settings.question_crop_dpi,
        extraction.questions,
        page.png_bytes,
    )
    count = 0
    for q, (crop_bytes, crop_source) in zip(extraction.questions, question_crops):
        crop_key = storage.question_crop_key(upload_id, page.page_number, q.source_question_number)
        storage.put_bytes(crop_key, crop_bytes, "image/png")
        _persist_question(
            db,
            q,
            upload_id=upload_id,
            page_number=page.page_number,
            crop_key=crop_key,
            crop_source=crop_source,
            model_name=model_used,
        )
        count += 1
    return count


# A page's own count needs to fall below this fraction of the job's median
# question-count-per-page to be considered "suspicious" rather than just a
# genuinely sparser page (real pages do vary — some are all long-stem
# questions, some pack in many short ones). Not user-configurable (yet).
SUSPICIOUS_PAGE_RATIO = 0.5


@celery_app.task(bind=True, name="workers.tasks.extract_upload")
def extract_upload(self, upload_id: str, job_id: str) -> dict:
    """Render and extract every page of an uploaded paper.

    Pages are processed concurrently (app/core/parallel.py,
    settings.ai_pipeline_max_workers) — each page independently retries and
    runs the full Gemini model-fallback chain, so one page's failure or one
    model's exhausted quota never stops the others. Persistence (this
    function's DB writes) stays single-threaded and happens as each page's
    result arrives, so job progress is still visible incrementally and there
    is exactly one writer — no concurrent-session or duplicate-insert risk.
    """
    settings = get_settings()
    db = SessionLocal()
    job = db.get(ExtractionJob, job_id)
    if job is None:
        # No job row to report failure against — nothing more we can do here.
        db.close()
        raise RuntimeError(f"Missing job {job_id}.")

    upload = None
    pdf_bytes = None
    try:
        upload = db.get(Upload, upload_id)
        if upload is None:
            raise RuntimeError(f"Missing upload {upload_id}.")

        job.status = "running"
        job.celery_task_id = self.request.id
        job.started_at = _now()
        upload.status = "processing"
        commit_with_retry(db)

        pdf_bytes = storage.get_bytes(upload.r2_key)
        pages = list(renderer.render_all(pdf_bytes, dpi=settings.render_dpi))
        job.pages_total = len(pages)
        upload.page_count = len(pages)
        commit_with_retry(db)

        declared_topics = read_declared_topics(renderer.extract_text_layer(pdf_bytes, 1))
        extracted_count = 0
        failed_pages: list[dict] = []
        # Per-page question counts, for the suspicious-page pass below —
        # only ever has entries for pages that actually succeeded (a page
        # persists nothing until _extract_one_page's quality gate passes).
        page_question_counts: dict[int, int] = {}
        retry_count = 0

        for r in run_concurrent(
            pages,
            lambda page: _extract_one_page(page, upload_id, declared_topics),
            max_workers=settings.ai_pipeline_max_workers,
            max_retries=PAGE_MAX_RETRIES,
        ):
            page = r.item
            retry_count += r.attempts - 1
            if r.ok:
                extraction = r.result["extraction"]
                model_used = r.result["model_used"]
                try:
                    # Per-question crops via the provider chain (embedded
                    # images today; a future fallback like YOLOv8 slots in
                    # without changing anything here — see crop_provider.py).
                    # Falls back to the full page, per question, on any
                    # mismatch.
                    count = _persist_page_result(db, upload_id, pdf_bytes, page, extraction, model_used, settings)
                    extracted_count += count
                    page_question_counts[page.page_number] = count
                    job.pages_done += 1
                except Exception as exc:
                    # Real, observed failure mode: a page's own extraction
                    # succeeds, but persisting it (storage.put_bytes for its
                    # crops) hits a transient error that outlasts storage.py's
                    # own 3-attempt retry. Persistence runs in this main
                    # thread, outside run_concurrent's per-page retry
                    # boundary — left uncaught, one page's storage hiccup
                    # crashed the entire 20-page job instead of being
                    # isolated like an extraction failure already is.
                    # Discard this page's partial, uncommitted writes so a
                    # later retry (e.g. backfill_missing_pages.py) never
                    # collides with a half-persisted row.
                    db.rollback()
                    failed_pages.append(
                        {
                            "page_number": page.page_number,
                            "error": f"{type(exc).__name__}: {exc}",
                            "attempts": r.attempts,
                        }
                    )
                    logger.error(
                        "Page %s extracted but failed to persist: %s",
                        page.page_number, exc,
                    )
            else:
                failed_pages.append(
                    {
                        "page_number": page.page_number,
                        "error": f"{type(r.error).__name__}: {r.error}",
                        "attempts": r.attempts,
                    }
                )
                logger.error(
                    "Page %s failed after %s attempt(s): %s",
                    page.page_number, r.attempts, r.error,
                )

            job.questions_extracted = extracted_count
            job.failed_pages = failed_pages
            job.last_progress_at = _now()
            # Commit per page so progress and partial failures are visible
            # while the job is still running, not only at the very end.
            commit_with_retry(db)

        # Suspicious-page pass: a page whose count is implausibly low
        # relative to the rest of THIS job's own pages (not just literally
        # zero, already caught above) gets one extra re-check. Can only run
        # now, after every page's count is known — an individual page has no
        # visibility into its siblings while run_concurrent is still going.
        suspicious_pages_detected = 0
        suspicious_pages_resolved = 0
        if len(page_question_counts) >= 2:
            median = statistics.median(page_question_counts.values())
            threshold = SUSPICIOUS_PAGE_RATIO * median
            pages_by_number = {p.page_number: p for p in pages}
            for page_number, count in list(page_question_counts.items()):
                if count >= threshold:
                    continue
                suspicious_pages_detected += 1
                retry_count += 1
                page_obj = pages_by_number[page_number]
                try:
                    retry_result = _extract_one_page(page_obj, upload_id, declared_topics)
                except Exception as exc:
                    logger.warning(
                        "Suspicious-page re-check failed for page %s (kept original %s question(s)): %s",
                        page_number, count, exc,
                    )
                    continue

                new_questions = retry_result["extraction"].questions
                if len(new_questions) <= count:
                    logger.info(
                        "Suspicious page %s: re-check did not improve (%s -> %s), keeping original",
                        page_number, count, len(new_questions),
                    )
                    continue

                # Strictly better — replace this page's previously-persisted
                # rows with the new, more complete set.
                old_question_ids = [
                    q.id for q in db.query(Question.id)
                    .filter_by(upload_id=upload.id, source_page_number=page_number)
                ]
                db.query(Option).filter(Option.question_id.in_(old_question_ids)).delete(synchronize_session=False)
                db.query(Question).filter_by(
                    upload_id=upload.id, source_page_number=page_number
                ).delete(synchronize_session=False)
                db.flush()

                new_count = _persist_page_result(
                    db, upload_id, pdf_bytes, page_obj,
                    retry_result["extraction"], retry_result["model_used"], settings,
                )
                extracted_count += new_count - count
                page_question_counts[page_number] = new_count
                suspicious_pages_resolved += 1
                job.questions_extracted = extracted_count
                job.last_progress_at = _now()
                commit_with_retry(db)

        job.finished_at = _now()
        if failed_pages:
            # Per Rules.md: a partial failure must stay visible to Admin, not
            # just the pages that did work — the failed-jobs view filters on
            # this status regardless of how many pages actually succeeded.
            job.status = "failed"
            job.error_message = (
                f"{len(failed_pages)}/{len(pages)} page(s) failed after retries — see failed_pages."
            )
        else:
            job.status = "succeeded"
        # Distinct from job.status: the upload has usable content in the
        # review queue as long as anything was extracted, even if some pages
        # of the same run failed.
        upload.status = "extracted" if extracted_count > 0 else "failed"

        # Quality report: build_report only sees final DB state, so this
        # run's own counters (pages_processed, retry_count, suspicious_*)
        # are merged in here rather than the report trying to reconstruct
        # them after the fact.
        report = build_report(db, upload.id, pdf_bytes=pdf_bytes)
        report["pages_processed"] = len(pages)
        report["retry_count"] = retry_count
        report["suspicious_pages_detected"] = suspicious_pages_detected
        report["suspicious_pages_resolved"] = suspicious_pages_resolved
        job.quality_report = report

        commit_with_retry(db)

        # Configurable orchestration (settings.auto_chain_classification,
        # default off — see config.py): queues classification for exactly
        # this upload once extraction produced anything, without touching
        # classify_questions/classification_service.py at all. Gated on
        # extracted_count, not job.status, matching upload.status's own
        # "content exists" convention above — a partial page failure
        # shouldn't block classifying what did come through.
        if settings.auto_chain_classification and extracted_count > 0:
            classification_job = ClassificationJob(upload_id=upload.id, status="queued")
            db.add(classification_job)
            commit_with_retry(db)
            async_result = classify_questions.delay(str(classification_job.id))
            classification_job.celery_task_id = async_result.id
            commit_with_retry(db)

        # Unified AI Processing (Phase 1, additive — settings.auto_chain_unified,
        # default off): queues the new single-call classification+answer-key+
        # validation stage alongside the legacy chain above, not instead of
        # it, so both remain triggerable during the verification window. See
        # app/ai_pipeline/unified_service.py.
        if settings.auto_chain_unified and extracted_count > 0:
            unified_job = UnifiedAIJob(upload_id=upload.id, status="queued")
            db.add(unified_job)
            commit_with_retry(db)
            async_result = process_unified.delay(str(unified_job.id))
            unified_job.celery_task_id = async_result.id
            commit_with_retry(db)

        return {
            "upload_id": upload_id,
            "questions_extracted": extracted_count,
            "pages_failed": len(failed_pages),
        }

    except Exception as exc:
        db.rollback()
        # Surfaced to Admin via the failed-jobs view, per Rules.md — never
        # only logged. This is for fatal, whole-job errors (e.g. the PDF
        # itself can't be fetched, or — as found live — a fresh worker
        # process whose mapper config isn't fully wired up yet) — individual
        # page failures are handled above and don't reach here. Covers
        # failures during the initial db.get(Upload, ...) too, not just
        # errors inside the main body, so a job never sits at "queued"
        # forever with no error_message.
        job.status = "failed"
        job.error_message = f"{type(exc).__name__}: {exc}"
        job.finished_at = _now()
        if upload is not None:
            upload.status = "failed"
        commit_with_retry(db)
        logger.exception("Extraction failed for upload %s", upload_id)
        # Real, observed failure mode: the per-page loop can finish 100% of
        # the real work (every question persisted) and then a *later* step
        # in this same run — build_report's own storage/render calls, or a
        # commit — hits a transient error (RemoteProtocolError, SSL EOF) that
        # lands here, marking the whole job "failed" despite the data being
        # complete. Rather than leave that stale for whoever next loads the
        # upload's admin page, check right now: if the data genuinely is
        # complete, this inserts a reconciliation row immediately, without
        # touching the failed row set just above (see app/core/jobs.py).
        if upload is not None:
            try:
                reconcile_completed_extraction_job(db, upload.id, pdf_bytes=pdf_bytes)
            except Exception:
                logger.exception(
                    "Post-failure completeness reconciliation itself failed for upload %s — "
                    "the failed job row above is still accurate and unaffected.",
                    upload_id,
                )
        raise
    finally:
        db.close()


@celery_app.task(bind=True, name="workers.tasks.classify_questions")
def classify_questions(self, job_id: str) -> dict:
    """Classifies (subject/chapter/topic/difficulty) every not-yet-classified
    question in scope for this job.

    Thin Celery entrypoint — the actual logic (concurrent dispatch via
    app/core/parallel.py, persistence, progress) lives in
    app/ai_pipeline/classification_service.py, same split as
    extract_upload/extractor.py.
    """
    db = SessionLocal()
    job = db.get(ClassificationJob, job_id)
    if job is None:
        raise RuntimeError(f"Missing classification job {job_id}.")

    job.celery_task_id = self.request.id
    commit_with_retry(db)

    try:
        result = run_classification_job(db, job)

        # Configurable orchestration (settings.auto_chain_answer_key,
        # default off — see config.py): queues answer-key generation for
        # exactly the same scope (job.upload_id, which may be None for a
        # system-wide run — generate_answer_keys/select_unanswered already
        # handle that) once classification produced anything, without
        # touching answer_key_service.py at all. Gated on questions_done,
        # matching extract_upload's own "content exists" gate above.
        # Pipeline order: extraction -> classification -> answer key ->
        # validation — the chain to validation now lives in
        # generate_answer_keys, not here.
        settings = get_settings()
        if settings.auto_chain_answer_key and result["questions_done"] > 0:
            answer_key_job = AnswerKeyJob(upload_id=job.upload_id, status="queued")
            db.add(answer_key_job)
            commit_with_retry(db)
            async_result = generate_answer_keys.delay(str(answer_key_job.id))
            answer_key_job.celery_task_id = async_result.id
            commit_with_retry(db)

        return result
    except Exception as exc:
        db.rollback()
        job.status = "failed"
        job.error_message = f"{type(exc).__name__}: {exc}"
        job.finished_at = _now()
        commit_with_retry(db)
        logger.exception("Classification failed for job %s", job_id)
        raise
    finally:
        db.close()


@celery_app.task(bind=True, name="workers.tasks.generate_answer_keys")
def generate_answer_keys(self, job_id: str) -> dict:
    """Determines the correct option for every not-yet-answered question in
    scope for this job, against its own stored crop image.

    Thin Celery entrypoint — the actual logic (concurrent dispatch via
    app/core/parallel.py, persistence, progress) lives in
    app/ai_pipeline/answer_key_service.py, same split as
    classify_questions/classification_service.py.
    """
    db = SessionLocal()
    job = db.get(AnswerKeyJob, job_id)
    if job is None:
        raise RuntimeError(f"Missing answer-key job {job_id}.")

    job.celery_task_id = self.request.id
    commit_with_retry(db)

    try:
        result = run_answer_key_job(db, job)

        # Configurable orchestration (settings.auto_chain_validation,
        # default off — see config.py): queues validation for exactly the
        # same scope once answer-key generation produced anything, without
        # touching validation_service.py at all.
        settings = get_settings()
        if settings.auto_chain_validation and result["questions_done"] > 0:
            validation_job = ValidationJob(upload_id=job.upload_id, status="queued")
            db.add(validation_job)
            commit_with_retry(db)
            async_result = validate_questions.delay(str(validation_job.id))
            validation_job.celery_task_id = async_result.id
            commit_with_retry(db)

        # Configurable orchestration (settings.auto_chain_verification,
        # default off — see config.py): queues independent verification
        # (solver + deterministic + AI verifier, see
        # app/ai_pipeline/verification_service.py) for exactly the same
        # scope, alongside validation above — the two are independent
        # post-answer-key checks, not sequentially dependent on each other.
        if settings.auto_chain_verification and result["questions_done"] > 0:
            verification_job = VerificationJob(upload_id=job.upload_id, status="queued")
            db.add(verification_job)
            commit_with_retry(db)
            async_result = run_verification.delay(str(verification_job.id))
            verification_job.celery_task_id = async_result.id
            commit_with_retry(db)

        return result
    except Exception as exc:
        db.rollback()
        job.status = "failed"
        job.error_message = f"{type(exc).__name__}: {exc}"
        job.finished_at = _now()
        commit_with_retry(db)
        logger.exception("Answer-key generation failed for job %s", job_id)
        raise
    finally:
        db.close()


@celery_app.task(bind=True, name="workers.tasks.validate_questions")
def validate_questions(self, job_id: str) -> dict:
    """Validates every not-yet-validated question in scope for this job
    against its own stored crop image.

    Thin Celery entrypoint — the actual logic (concurrent dispatch via
    app/core/parallel.py, persistence, progress) lives in
    app/ai_pipeline/validation_service.py, same split as
    classify_questions/classification_service.py.
    """
    db = SessionLocal()
    job = db.get(ValidationJob, job_id)
    if job is None:
        raise RuntimeError(f"Missing validation job {job_id}.")

    job.celery_task_id = self.request.id
    commit_with_retry(db)

    try:
        return run_validation_job(db, job)
    except Exception as exc:
        db.rollback()
        job.status = "failed"
        job.error_message = f"{type(exc).__name__}: {exc}"
        job.finished_at = _now()
        commit_with_retry(db)
        logger.exception("Validation failed for job %s", job_id)
        raise
    finally:
        db.close()


@celery_app.task(bind=True, name="workers.tasks.process_unified")
def process_unified(self, job_id: str) -> dict:
    """Classifies, answers, and self-validates every not-yet-classified
    question in scope for this job in ONE call per question — replaces
    classify_questions + generate_answer_keys + validate_questions'
    combined work for questions that go through this stage instead.

    Thin Celery entrypoint — the actual logic lives in
    app/ai_pipeline/unified_service.py, same split as every other stage.
    This is the last stage in the chain (no further auto-chaining): the
    confidence-gated second validation pass, when needed, already runs
    inside run_unified_job itself.
    """
    db = SessionLocal()
    job = db.get(UnifiedAIJob, job_id)
    if job is None:
        raise RuntimeError(f"Missing unified AI job {job_id}.")

    job.celery_task_id = self.request.id
    commit_with_retry(db)

    try:
        return run_unified_job(db, job)
    except Exception as exc:
        db.rollback()
        job.status = "failed"
        job.error_message = f"{type(exc).__name__}: {exc}"
        job.finished_at = _now()
        commit_with_retry(db)
        logger.exception("Unified AI processing failed for job %s", job_id)
        raise
    finally:
        db.close()


@celery_app.task(bind=True, name="workers.tasks.run_verification")
def run_verification(self, job_id: str) -> dict:
    """Independently re-solves, deterministically checks, and (when needed)
    AI-verifies every not-yet-verified, already-answer-keyed question in
    scope for this job — see app/ai_pipeline/verification_service.py's
    module docstring for why the existing answer key is treated as
    untrusted reference data throughout, not a starting assumption.

    Thin Celery entrypoint — the actual logic lives in
    verification_service.py, same split as every other stage. Last stage
    in the chain: nothing auto-chains after verification.
    """
    db = SessionLocal()
    job = db.get(VerificationJob, job_id)
    if job is None:
        raise RuntimeError(f"Missing verification job {job_id}.")

    job.celery_task_id = self.request.id
    commit_with_retry(db)

    try:
        return run_verification_job(db, job)
    except Exception as exc:
        db.rollback()
        job.status = "failed"
        job.error_message = f"{type(exc).__name__}: {exc}"
        job.finished_at = _now()
        commit_with_retry(db)
        logger.exception("Verification failed for job %s", job_id)
        raise
    finally:
        db.close()


@celery_app.task(bind=True, name="workers.tasks.run_question_paper_ingestion")
def run_question_paper_ingestion(
    self, job_id: str, question_filename: str, solution_filename: str, admin_id: str
) -> dict:
    """New pdf_ingest pipeline (QUESTION-BANK-PIPELINE-PLAN.md), admin
    endpoint entrypoint. Thin — the actual logic lives in
    ingestion_job_service.run_question_paper_ingestion_job, same split as
    every other stage. The two source PDFs are downloaded from their
    staging storage keys (uploaded synchronously by the router before this
    task was queued) rather than passed through the broker.
    """
    db = SessionLocal()
    job = db.get(QuestionPaperIngestionJob, job_id)
    if job is None:
        raise RuntimeError(f"Missing question-paper ingestion job {job_id}.")

    job.status = "running"
    job.started_at = _now()
    job.celery_task_id = self.request.id
    commit_with_retry(db)

    try:
        return run_question_paper_ingestion_job(
            db, job,
            question_filename=question_filename,
            solution_filename=solution_filename,
            admin_id=uuid.UUID(admin_id),
        )
    except Exception as exc:
        db.rollback()
        job.status = "failed"
        job.error_message = f"{type(exc).__name__}: {exc}"
        job.finished_at = _now()
        commit_with_retry(db)
        logger.exception("Question-paper ingestion failed for job %s", job_id)
        raise
    finally:
        db.close()
