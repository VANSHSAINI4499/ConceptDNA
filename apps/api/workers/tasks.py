"""Celery tasks for the Admin ingestion pipeline.

Flow: stored PDF → render page → vision extraction → confidence score →
persist as pending_review. Nothing here ever publishes a question.
"""

import logging
from datetime import datetime, timezone

from app.ai_pipeline import renderer
from app.ai_pipeline.confidence import score_question
from app.ai_pipeline.extractor import extract_page, read_declared_topics
from app.ai_pipeline.schemas import ExtractedQuestion
from app.core import storage
from app.core.config import get_settings
from app.core.db import SessionLocal
from app.questions.ingestion_models import ExtractionJob, Upload
from app.questions.models import Option, Question
from workers.celery_app import celery_app

logger = logging.getLogger("conceptdna.worker")


def _now():
    return datetime.now(timezone.utc)


def _persist_question(
    db,
    q: ExtractedQuestion,
    *,
    upload_id,
    page_number: int,
    crop_key: str,
    model_name: str,
) -> Question:
    result = score_question(q)

    question = Question(
        question_type=q.question_type,
        stem_text=q.stem_text,
        # Rules.md: the source page-image crop is persisted for every question,
        # so a flagged extraction can be re-checked against the original.
        source_page_image_url=crop_key,
        confidence_score=result.score,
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


@celery_app.task(bind=True, name="workers.tasks.extract_upload")
def extract_upload(self, upload_id: str, job_id: str) -> dict:
    """Render and extract every page of an uploaded paper."""
    settings = get_settings()
    db = SessionLocal()
    job = db.get(ExtractionJob, job_id)
    upload = db.get(Upload, upload_id)

    if job is None or upload is None:
        raise RuntimeError(f"Missing job {job_id} or upload {upload_id}.")

    job.status = "running"
    job.celery_task_id = self.request.id
    job.started_at = _now()
    upload.status = "processing"
    db.commit()

    try:
        pdf_bytes = storage.get_bytes(upload.r2_key)
        total_pages = renderer.page_count(pdf_bytes)
        job.pages_total = total_pages
        upload.page_count = total_pages
        db.commit()

        declared_topics = read_declared_topics(renderer.extract_text_layer(pdf_bytes, 1))
        extracted_count = 0

        for page in renderer.render_all(pdf_bytes, dpi=settings.render_dpi):
            page_key = storage.page_image_key(upload_id, page.page_number)
            storage.put_bytes(page_key, page.png_bytes, "image/png")

            result = extract_page(page.png_bytes, page.page_number, declared_topics)

            for q in result.questions:
                # Full-page crop for now. Per-question region cropping is a
                # refinement; storing the page guarantees the source is never
                # lost, which is what Rules.md actually requires.
                crop_key = storage.question_crop_key(
                    upload_id, page.page_number, q.source_question_number
                )
                storage.put_bytes(crop_key, page.png_bytes, "image/png")
                _persist_question(
                    db,
                    q,
                    upload_id=upload.id,
                    page_number=page.page_number,
                    crop_key=crop_key,
                    model_name=settings.openai_extraction_model,
                )
                extracted_count += 1

            job.pages_done = page.page_number
            job.questions_extracted = extracted_count
            # Commit per page so a failure at page 14 keeps pages 1-13.
            db.commit()

        job.status = "succeeded"
        job.finished_at = _now()
        upload.status = "extracted"
        db.commit()
        return {"upload_id": upload_id, "questions_extracted": extracted_count}

    except Exception as exc:
        db.rollback()
        # Surfaced to Admin via the failed-jobs view, per Rules.md — never
        # only logged.
        job.status = "failed"
        job.error_message = f"{type(exc).__name__}: {exc}"
        job.finished_at = _now()
        upload.status = "failed"
        db.commit()
        logger.exception("Extraction failed for upload %s", upload_id)
        raise
    finally:
        db.close()
