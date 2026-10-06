import hashlib
import io
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from PIL import Image as PILImage, ImageDraw
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, contains_eager

from app.admin.schemas import (
    AnswerKeyJobCreate,
    AnswerKeyJobResponse,
    AnswerKeyNotes,
    BulkApproveRequest,
    BulkApproveResponse,
    ChapterCoverageItem,
    ClassificationJobCreate,
    ClassificationJobResponse,
    ConsentPendingItem,
    ConsentResendRequest,
    ConsentResendResponse,
    CropOptionImageRequest,
    ExtractionJobResponse,
    GenerateQuestionDraftRequest,
    GeneratedDraftPreview,
    GeneratedOptionPreview,
    IntegrityReviewInfo,
    QuestionAnalyticsItem,
    IntegrityReviewResolveRequest,
    JobReconcileResponse,
    OptionResponse,
    PaginatedQuestions,
    QuestionDetailResponse,
    QuestionListItem,
    QuestionPaperIngestionJobResponse,
    QuestionRejectRequest,
    QuestionUpdate,
    QuestionUsageResponse,
    SaveQuestionDraftRequest,
    UnifiedAIJobCreate,
    UnifiedAIJobResponse,
    UploadResponse,
    ValidationJobCreate,
    ValidationJobResponse,
    ValidationNotes,
    VerificationJobCreate,
    VerificationJobResponse,
)
from app.audit.service import log_admin_action
from app.auth.consent import build_verification_link, generate_token, log_verification_link
from app.auth.models import ConsentRecord, Profile
from app.billing.schemas import AdminPlanResponse, CreatePlanRequest, UpdatePlanRequest
from app.billing.service import (
    DuplicatePlanCodeError,
    PlanNotFoundError,
    create_plan,
    list_all_plans,
    update_plan,
)
from app.ai_pipeline.pdf_ingest.content_quality import content_corruption_reasons
from app.ai_pipeline.pdf_ingest.ingestion_job_service import staging_key
from app.ai_pipeline.pdf_ingest.pairing import PairingOutcome, pair_documents
from app.ai_pipeline.pdf_ingest.persistence import check_duplicate_source_documents
from app.ai_pipeline.question_generation import generate_question_draft
from app.ai_pipeline.question_structure import compute_intro_text
from app.ai_pipeline.renderer import extract_text_layer
from app.core import storage
from app.core.config import get_settings
from app.core.db import get_db
from app.core.jobs import reconcile_completed_extraction_job, reconcile_stale_jobs
from app.core.security import require_role
from app.questions.answer_key_models import AnswerKeyJob
from app.questions.classification_models import ClassificationJob
from app.questions.ingestion_models import ExtractionJob, Upload
from app.questions.models import STANDARDS, Option, Question
from app.questions.source_document_models import (
    QUESTION_PAPER_EXTRACTION_ENGINES,
    QuestionPaperIngestionJob,
    SourceDocument,
    TestPaper,
)
from app.questions.unified_ai_models import UnifiedAIJob
from app.questions.validation_models import ValidationJob
from app.questions.verification_models import VerificationJob
from app.tests.models import Attempt, AttemptAnswer, TestQuestion
from app.content.models import Chapter, Subject
from app.core.pagination import Page, PageParams

router = APIRouter(prefix="/admin", tags=["admin"])

PDF_MAGIC = b"%PDF-"


def _validate_pdf_bytes(contents: bytes, field: str) -> None:
    """Same three checks create_upload already applies to its one file —
    factored out so the two-file question-paper endpoint doesn't duplicate
    them. Magic bytes, not filename or client-supplied content type."""
    if not contents:
        raise HTTPException(
            status_code=400, detail={"code": "empty_file", "message": "The uploaded file is empty.", "field": field}
        )
    if not contents.startswith(PDF_MAGIC):
        raise HTTPException(
            status_code=400, detail={"code": "not_a_pdf", "message": "That file is not a PDF.", "field": field}
        )
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    if len(contents) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail={
                "code": "file_too_large",
                "message": f"PDF exceeds the {get_settings().max_upload_mb} MB limit.",
                "field": field,
            },
        )


def _job_response(job: ExtractionJob) -> ExtractionJobResponse:
    return ExtractionJobResponse(
        id=str(job.id),
        upload_id=str(job.upload_id),
        status=job.status,
        pages_total=job.pages_total,
        pages_done=job.pages_done,
        pages_failed=job.pages_failed,
        failed_pages=job.failed_pages,
        questions_extracted=job.questions_extracted,
        quality_report=job.quality_report,
        error_message=job.error_message,
        created_at=job.created_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
    )


def _classification_job_response(job: ClassificationJob) -> ClassificationJobResponse:
    return ClassificationJobResponse(
        id=str(job.id),
        status=job.status,
        upload_id=str(job.upload_id) if job.upload_id else None,
        questions_total=job.questions_total,
        questions_done=job.questions_done,
        questions_remaining=job.questions_remaining,
        questions_failed=job.questions_failed,
        questions_retried=job.questions_retried,
        failed_questions=job.failed_questions,
        error_message=job.error_message,
        created_at=job.created_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
    )


def _validation_job_response(job: ValidationJob) -> ValidationJobResponse:
    return ValidationJobResponse(
        id=str(job.id),
        status=job.status,
        upload_id=str(job.upload_id) if job.upload_id else None,
        questions_total=job.questions_total,
        questions_done=job.questions_done,
        questions_remaining=job.questions_remaining,
        questions_failed=job.questions_failed,
        questions_retried=job.questions_retried,
        failed_questions=job.failed_questions,
        error_message=job.error_message,
        created_at=job.created_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
    )


def _answer_key_job_response(job: AnswerKeyJob) -> AnswerKeyJobResponse:
    return AnswerKeyJobResponse(
        id=str(job.id),
        status=job.status,
        upload_id=str(job.upload_id) if job.upload_id else None,
        questions_total=job.questions_total,
        questions_done=job.questions_done,
        questions_remaining=job.questions_remaining,
        questions_failed=job.questions_failed,
        questions_retried=job.questions_retried,
        failed_questions=job.failed_questions,
        error_message=job.error_message,
        created_at=job.created_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
    )


def _verification_job_response(job: VerificationJob) -> VerificationJobResponse:
    return VerificationJobResponse(
        id=str(job.id),
        status=job.status,
        upload_id=str(job.upload_id) if job.upload_id else None,
        questions_total=job.questions_total,
        questions_done=job.questions_done,
        questions_remaining=job.questions_remaining,
        questions_failed=job.questions_failed,
        questions_retried=job.questions_retried,
        failed_questions=job.failed_questions,
        error_message=job.error_message,
        created_at=job.created_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
    )


def _unified_job_response(job: UnifiedAIJob) -> UnifiedAIJobResponse:
    return UnifiedAIJobResponse(
        id=str(job.id),
        status=job.status,
        upload_id=str(job.upload_id) if job.upload_id else None,
        questions_total=job.questions_total,
        questions_done=job.questions_done,
        questions_remaining=job.questions_remaining,
        questions_failed=job.questions_failed,
        questions_retried=job.questions_retried,
        failed_questions=job.failed_questions,
        error_message=job.error_message,
        created_at=job.created_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
    )


def _question_list_item(q: Question) -> QuestionListItem:
    extra = q.extra or {}
    classification = extra.get("classification") or {}
    integrity_review = extra.get("integrity_review") or {}
    return QuestionListItem(
        id=str(q.id),
        upload_id=str(q.upload_id) if q.upload_id else None,
        source_page_number=q.source_page_number,
        source_question_number=q.source_question_number,
        question_number=q.question_number,
        question_type=q.question_type,
        subject=q.subject,
        chapter=q.chapter,
        topic=q.topic,
        difficulty=q.difficulty,
        status=q.status,
        confidence_score=q.confidence_score,
        extraction_confidence=q.extraction_confidence,
        classification_confidence=q.classification_confidence,
        validation_confidence=q.validation_confidence,
        answer_key_confidence=q.answer_key_confidence,
        needs_priority_review=bool(extra.get("needs_priority_review", False)),
        extraction_model=q.extraction_model,
        classification_model=classification.get("model"),
        crop_source=extra.get("crop_source"),
        integrity_review_status=integrity_review.get("status"),
        integrity_review_severity=integrity_review.get("severity"),
        verification_status=q.verification_status,
        verification_confidence=q.verification_confidence,
        is_retired=q.is_retired,
        tags=q.tags or [],
        created_at=q.created_at,
    )


def _option_response(o: Option) -> OptionResponse:
    return OptionResponse(
        id=str(o.id),
        option_type=o.option_type,
        content=o.content,
        image_url=storage.presigned_url(o.image_url) if o.image_url else None,
        is_correct=o.is_correct,
        order_index=o.order_index,
        label=o.label,
    )


def _stored_explanation(q: Question) -> str:
    """The one place explanation text lives for a Student-facing read
    (app/tests/router.py reads exactly this) — extra["answer_key"]
    ["explanation"], written by the vision pipeline and by pdf_ingest
    (4b-i). Always returns a str so callers can `.strip()` freely."""
    return ((q.extra or {}).get("answer_key") or {}).get("explanation") or ""


def _content_corruption(q: Question) -> list[str]:
    return content_corruption_reasons(q.stem_text, [(o.order_index, o.content) for o in q.options])


def _question_detail_response(q: Question) -> QuestionDetailResponse:
    extra = q.extra or {}
    classification = extra.get("classification") or {}
    validation = extra.get("validation") or {}
    answer_key = extra.get("answer_key") or {}
    integrity_review = extra.get("integrity_review") or {}

    # The vision pipeline writes the full answer_key shape
    # (correct_option_order_index / is_ambiguous / explanation / reasoning);
    # the pdf_ingest path (and the explanation backfill) writes only
    # {"explanation": ...} into the SAME key, because that's what the
    # Student result-page read path already reads (app/tests/router.py).
    # Fill the vision-only fields with neutral defaults so a partial
    # answer_key still surfaces its explanation here instead of 500-ing
    # AnswerKeyNotes validation.
    answer_key_notes = (
        AnswerKeyNotes(
            correct_option_order_index=answer_key.get("correct_option_order_index", 0),
            is_ambiguous=bool(answer_key.get("is_ambiguous", False)),
            explanation=answer_key.get("explanation", "") or "",
            reasoning=answer_key.get("reasoning", "") or "",
        )
        if answer_key
        else None
    )
    return QuestionDetailResponse(
        id=str(q.id),
        upload_id=str(q.upload_id) if q.upload_id else None,
        source_page_number=q.source_page_number,
        source_question_number=q.source_question_number,
        question_number=q.question_number,
        question_type=q.question_type,
        stem_text=q.stem_text,
        structured_content=q.structured_content,
        intro_text=compute_intro_text(q.question_type, q.stem_text or "") if q.structured_content else None,
        options=[_option_response(o) for o in sorted(q.options, key=lambda o: o.order_index)],
        subject=q.subject,
        chapter=q.chapter,
        topic=q.topic,
        difficulty=q.difficulty,
        estimated_time_seconds=q.estimated_time_seconds,
        status=q.status,
        confidence_score=q.confidence_score,
        extraction_confidence=q.extraction_confidence,
        classification_confidence=q.classification_confidence,
        validation_confidence=q.validation_confidence,
        answer_key_confidence=q.answer_key_confidence,
        needs_priority_review=bool(extra.get("needs_priority_review", False)),
        confidence_reasons=extra.get("confidence_reasons", []),
        has_figure=bool(extra.get("has_figure", False)),
        structured_data=extra.get("structured_data", {}),
        uncertainty_notes=extra.get("uncertainty_notes", ""),
        extraction_model=q.extraction_model,
        classification_model=classification.get("model"),
        classification_uncertainty_notes=classification.get("uncertainty_notes"),
        crop_source=extra.get("crop_source"),
        image_url=storage.presigned_url(q.source_page_image_url),
        solution_image_url=(
            storage.presigned_url(_solution_page_image_key)
            if (_solution_page_image_key := (extra.get("pdf_ingest") or {}).get("solution_page_image_key"))
            else None
        ),
        figure_image_url=storage.presigned_url(extra["figure_image_key"]) if extra.get("figure_image_key") else None,
        validation_model=validation.get("model"),
        validation_notes=ValidationNotes(**validation) if validation else None,
        answer_key_model=answer_key.get("model"),
        answer_key_notes=answer_key_notes,
        integrity_review=IntegrityReviewInfo(**integrity_review) if integrity_review else None,
        verification_status=q.verification_status,
        verification_confidence=q.verification_confidence,
        verification_version=q.verification_version,
        verified_at=q.verified_at,
        is_retired=q.is_retired,
        tags=q.tags or [],
        metadata=q.extra,
        created_at=q.created_at,
        updated_at=q.updated_at,
    )


def _question_paper_job_response(job: QuestionPaperIngestionJob) -> QuestionPaperIngestionJobResponse:
    return QuestionPaperIngestionJobResponse(
        id=str(job.id),
        status=job.status,
        extraction_engine=job.extraction_engine,
        test_paper_id=str(job.test_paper_id),
        report=job.report,
        error_message=job.error_message,
        created_at=job.created_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
        pages_done=job.pages_done,
        page_count=job.page_count,
        current_stage=job.current_stage,
    )


def _upload_response(upload: Upload) -> UploadResponse:
    return UploadResponse(
        id=str(upload.id),
        filename=upload.filename,
        file_size_bytes=upload.file_size_bytes,
        page_count=upload.page_count,
        status=upload.status,
        created_at=upload.created_at,
        jobs=[_job_response(j) for j in upload.jobs],
    )


@router.post("/uploads", response_model=UploadResponse, status_code=201)
async def create_upload(
    file: UploadFile = File(...),
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> UploadResponse:
    """Store a question-paper PDF and queue it for extraction."""
    reconcile_stale_jobs(db, ExtractionJob)
    settings = get_settings()
    contents = await file.read()

    if not contents:
        raise HTTPException(
            status_code=400, detail={"code": "empty_file", "message": "The uploaded file is empty.", "field": "file"}
        )

    # Check the magic bytes, not the filename or client-supplied content type.
    if not contents.startswith(PDF_MAGIC):
        raise HTTPException(
            status_code=400,
            detail={"code": "not_a_pdf", "message": "That file is not a PDF.", "field": "file"},
        )

    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(contents) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail={
                "code": "file_too_large",
                "message": f"PDF exceeds the {settings.max_upload_mb} MB limit.",
                "field": "file",
            },
        )

    upload_id = uuid.uuid4()
    key = storage.upload_pdf_key(str(upload_id), file.filename or "paper.pdf")
    storage.put_bytes(key, contents, "application/pdf")

    upload = Upload(
        id=upload_id,
        filename=file.filename or "paper.pdf",
        r2_key=key,
        file_size_bytes=len(contents),
        uploaded_by=admin.id,
        status="uploaded",
    )
    db.add(upload)
    db.flush()

    job = ExtractionJob(upload_id=upload.id, status="queued")
    db.add(job)
    db.commit()
    db.refresh(upload)

    # Imported here so the API can boot and serve auth routes without a broker
    # configured — the import chain pulls in Celery config.
    from workers.tasks import extract_upload

    async_result = extract_upload.delay(str(upload.id), str(job.id))
    job.celery_task_id = async_result.id
    db.commit()
    db.refresh(upload)

    return _upload_response(upload)


@router.get("/uploads", response_model=list[UploadResponse])
def list_uploads(
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> list[UploadResponse]:
    uploads = db.query(Upload).order_by(Upload.created_at.desc()).all()
    return [_upload_response(u) for u in uploads]


@router.get("/uploads/{upload_id}", response_model=UploadResponse)
def get_upload(
    upload_id: uuid.UUID,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> UploadResponse:
    upload = db.get(Upload, upload_id)
    if upload is None:
        raise HTTPException(
            status_code=404, detail={"code": "not_found", "message": "No such upload."}
        )
    # Self-heals a stale "failed" ExtractionJob left behind by a recovery
    # path (e.g. scripts/backfill_missing_pages.py) that filled in the
    # missing questions but didn't reconcile the job row itself — see
    # app/core/jobs.py. No-op (and no extra storage fetch) for the common
    # case where the latest job already accurately says "succeeded".
    reconcile_completed_extraction_job(db, upload_id)
    db.refresh(upload)
    return _upload_response(upload)


@router.get("/jobs/failed", response_model=list[ExtractionJobResponse])
def list_failed_jobs(
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> list[ExtractionJobResponse]:
    """Failed-jobs view — Rules.md requires Celery failures be visible to
    Admin, not just written to a log."""
    jobs = (
        db.query(ExtractionJob)
        .filter(ExtractionJob.status == "failed")
        .order_by(ExtractionJob.finished_at.desc())
        .all()
    )
    return [_job_response(j) for j in jobs]


@router.post("/jobs/reconcile-stale", response_model=JobReconcileResponse)
def reconcile_stale_jobs_endpoint(
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> JobReconcileResponse:
    """Manual on-demand sweep across all four job types — the same check
    each job-creation endpoint already runs automatically before starting a
    new job, exposed directly for an Admin who wants to clean up a stuck
    "running" row without needing to start a new job first."""
    return JobReconcileResponse(
        extraction_jobs=reconcile_stale_jobs(db, ExtractionJob),
        classification_jobs=reconcile_stale_jobs(db, ClassificationJob),
        validation_jobs=reconcile_stale_jobs(db, ValidationJob),
        answer_key_jobs=reconcile_stale_jobs(db, AnswerKeyJob),
        unified_ai_jobs=reconcile_stale_jobs(db, UnifiedAIJob),
        verification_jobs=reconcile_stale_jobs(db, VerificationJob),
    )


@router.post("/classification-jobs", response_model=ClassificationJobResponse, status_code=201)
def create_classification_job(
    body: ClassificationJobCreate,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> ClassificationJobResponse:
    """Queues classification (subject/chapter/topic/difficulty) for every
    currently-unclassified question, optionally scoped to one upload."""
    reconcile_stale_jobs(db, ClassificationJob)
    upload_id = None
    if body.upload_id is not None:
        upload_id = uuid.UUID(body.upload_id)
        if db.get(Upload, upload_id) is None:
            raise HTTPException(
                status_code=404, detail={"code": "not_found", "message": "No such upload."}
            )

    job = ClassificationJob(upload_id=upload_id, status="queued")
    db.add(job)
    db.commit()
    db.refresh(job)

    # Imported here so the API can boot and serve auth routes without a
    # broker configured — same reason as create_upload's deferred import.
    from workers.tasks import classify_questions

    async_result = classify_questions.delay(str(job.id))
    job.celery_task_id = async_result.id
    db.commit()
    db.refresh(job)

    return _classification_job_response(job)


@router.get("/classification-jobs", response_model=list[ClassificationJobResponse])
def list_classification_jobs(
    upload_id: uuid.UUID | None = Query(default=None),
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> list[ClassificationJobResponse]:
    query = db.query(ClassificationJob)
    if upload_id is not None:
        query = query.filter(ClassificationJob.upload_id == upload_id)
    jobs = query.order_by(ClassificationJob.created_at.desc()).all()
    return [_classification_job_response(j) for j in jobs]


@router.get("/classification-jobs/{job_id}", response_model=ClassificationJobResponse)
def get_classification_job(
    job_id: uuid.UUID,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> ClassificationJobResponse:
    job = db.get(ClassificationJob, job_id)
    if job is None:
        raise HTTPException(
            status_code=404, detail={"code": "not_found", "message": "No such classification job."}
        )
    return _classification_job_response(job)


@router.post("/validation-jobs", response_model=ValidationJobResponse, status_code=201)
def create_validation_job(
    body: ValidationJobCreate,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> ValidationJobResponse:
    """Queues validation (checks an already-extracted/classified question
    against its own stored crop) for every currently-unvalidated question,
    optionally scoped to one upload."""
    reconcile_stale_jobs(db, ValidationJob)
    upload_id = None
    if body.upload_id is not None:
        upload_id = uuid.UUID(body.upload_id)
        if db.get(Upload, upload_id) is None:
            raise HTTPException(
                status_code=404, detail={"code": "not_found", "message": "No such upload."}
            )

    job = ValidationJob(upload_id=upload_id, status="queued")
    db.add(job)
    db.commit()
    db.refresh(job)

    # Imported here so the API can boot and serve auth routes without a
    # broker configured — same reason as create_upload's deferred import.
    from workers.tasks import validate_questions

    async_result = validate_questions.delay(str(job.id))
    job.celery_task_id = async_result.id
    db.commit()
    db.refresh(job)

    return _validation_job_response(job)


@router.get("/validation-jobs", response_model=list[ValidationJobResponse])
def list_validation_jobs(
    upload_id: uuid.UUID | None = Query(default=None),
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> list[ValidationJobResponse]:
    query = db.query(ValidationJob)
    if upload_id is not None:
        query = query.filter(ValidationJob.upload_id == upload_id)
    jobs = query.order_by(ValidationJob.created_at.desc()).all()
    return [_validation_job_response(j) for j in jobs]


@router.get("/validation-jobs/{job_id}", response_model=ValidationJobResponse)
def get_validation_job(
    job_id: uuid.UUID,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> ValidationJobResponse:
    job = db.get(ValidationJob, job_id)
    if job is None:
        raise HTTPException(
            status_code=404, detail={"code": "not_found", "message": "No such validation job."}
        )
    return _validation_job_response(job)


@router.post("/answer-key-jobs", response_model=AnswerKeyJobResponse, status_code=201)
def create_answer_key_job(
    body: AnswerKeyJobCreate,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> AnswerKeyJobResponse:
    """Queues answer-key generation (determines the correct option for an
    already-extracted/classified question against its own stored crop) for
    every currently-unanswered question, optionally scoped to one upload."""
    reconcile_stale_jobs(db, AnswerKeyJob)
    upload_id = None
    if body.upload_id is not None:
        upload_id = uuid.UUID(body.upload_id)
        if db.get(Upload, upload_id) is None:
            raise HTTPException(
                status_code=404, detail={"code": "not_found", "message": "No such upload."}
            )

    job = AnswerKeyJob(upload_id=upload_id, status="queued")
    db.add(job)
    db.commit()
    db.refresh(job)

    # Imported here so the API can boot and serve auth routes without a
    # broker configured — same reason as create_upload's deferred import.
    from workers.tasks import generate_answer_keys

    async_result = generate_answer_keys.delay(str(job.id))
    job.celery_task_id = async_result.id
    db.commit()
    db.refresh(job)

    return _answer_key_job_response(job)


@router.get("/answer-key-jobs", response_model=list[AnswerKeyJobResponse])
def list_answer_key_jobs(
    upload_id: uuid.UUID | None = Query(default=None),
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> list[AnswerKeyJobResponse]:
    query = db.query(AnswerKeyJob)
    if upload_id is not None:
        query = query.filter(AnswerKeyJob.upload_id == upload_id)
    jobs = query.order_by(AnswerKeyJob.created_at.desc()).all()
    return [_answer_key_job_response(j) for j in jobs]


@router.get("/answer-key-jobs/{job_id}", response_model=AnswerKeyJobResponse)
def get_answer_key_job(
    job_id: uuid.UUID,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> AnswerKeyJobResponse:
    job = db.get(AnswerKeyJob, job_id)
    if job is None:
        raise HTTPException(
            status_code=404, detail={"code": "not_found", "message": "No such answer-key job."}
        )
    return _answer_key_job_response(job)


@router.post("/unified-jobs", response_model=UnifiedAIJobResponse, status_code=201)
def create_unified_job(
    body: UnifiedAIJobCreate,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> UnifiedAIJobResponse:
    """Queues Unified AI Processing (classification + answer-key + self-
    validation in one call per question, see app/ai_pipeline/unified_service.py)
    for every currently-unclassified question, optionally scoped to one
    upload. Phase 1: runs alongside, not instead of, the three legacy job
    types above."""
    reconcile_stale_jobs(db, UnifiedAIJob)
    upload_id = None
    if body.upload_id is not None:
        upload_id = uuid.UUID(body.upload_id)
        if db.get(Upload, upload_id) is None:
            raise HTTPException(
                status_code=404, detail={"code": "not_found", "message": "No such upload."}
            )

    job = UnifiedAIJob(upload_id=upload_id, status="queued")
    db.add(job)
    db.commit()
    db.refresh(job)

    # Imported here so the API can boot and serve auth routes without a
    # broker configured — same reason as create_upload's deferred import.
    from workers.tasks import process_unified

    async_result = process_unified.delay(str(job.id))
    job.celery_task_id = async_result.id
    db.commit()
    db.refresh(job)

    return _unified_job_response(job)


@router.get("/unified-jobs", response_model=list[UnifiedAIJobResponse])
def list_unified_jobs(
    upload_id: uuid.UUID | None = Query(default=None),
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> list[UnifiedAIJobResponse]:
    query = db.query(UnifiedAIJob)
    if upload_id is not None:
        query = query.filter(UnifiedAIJob.upload_id == upload_id)
    jobs = query.order_by(UnifiedAIJob.created_at.desc()).all()
    return [_unified_job_response(j) for j in jobs]


@router.get("/unified-jobs/{job_id}", response_model=UnifiedAIJobResponse)
def get_unified_job(
    job_id: uuid.UUID,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> UnifiedAIJobResponse:
    job = db.get(UnifiedAIJob, job_id)
    if job is None:
        raise HTTPException(
            status_code=404, detail={"code": "not_found", "message": "No such unified AI job."}
        )
    return _unified_job_response(job)


@router.post("/verification-jobs", response_model=VerificationJobResponse, status_code=201)
def create_verification_job(
    body: VerificationJobCreate,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> VerificationJobResponse:
    """Queues independent verification (solver + deterministic + AI
    verifier, see app/ai_pipeline/verification_service.py) for every
    currently-unverified, already-answer-keyed question, optionally scoped
    to one upload. The existing answer key is treated as untrusted
    reference data — see that module's docstring.

    force_reverify=True re-verifies ALREADY-verified questions — requires
    a non-empty question_ids (never an implicit whole-bank reverify);
    validated here AND in select_unverified (defense in depth)."""
    reconcile_stale_jobs(db, VerificationJob)
    upload_id = None
    if body.upload_id is not None:
        upload_id = uuid.UUID(body.upload_id)
        if db.get(Upload, upload_id) is None:
            raise HTTPException(
                status_code=404, detail={"code": "not_found", "message": "No such upload."}
            )

    if body.force_reverify and not body.question_ids:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "question_ids_required",
                "message": "force_reverify requires a non-empty question_ids list — an explicit "
                           "re-verification always names exactly which questions.",
                "field": "question_ids",
            },
        )

    job = VerificationJob(
        upload_id=upload_id, status="queued",
        force_reverify=body.force_reverify, question_ids=body.question_ids,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    # Imported here so the API can boot and serve auth routes without a
    # broker configured — same reason as create_upload's deferred import.
    from workers.tasks import run_verification

    async_result = run_verification.delay(str(job.id))
    job.celery_task_id = async_result.id
    db.commit()
    db.refresh(job)

    return _verification_job_response(job)


@router.get("/verification-jobs", response_model=list[VerificationJobResponse])
def list_verification_jobs(
    upload_id: uuid.UUID | None = Query(default=None),
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> list[VerificationJobResponse]:
    query = db.query(VerificationJob)
    if upload_id is not None:
        query = query.filter(VerificationJob.upload_id == upload_id)
    jobs = query.order_by(VerificationJob.created_at.desc()).all()
    return [_verification_job_response(j) for j in jobs]


@router.get("/verification-jobs/{job_id}", response_model=VerificationJobResponse)
def get_verification_job(
    job_id: uuid.UUID,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> VerificationJobResponse:
    job = db.get(VerificationJob, job_id)
    if job is None:
        raise HTTPException(
            status_code=404, detail={"code": "not_found", "message": "No such verification job."}
        )
    return _verification_job_response(job)


# --- New question-bank pipeline (QUESTION-BANK-PIPELINE-PLAN.md), Phase
# 10.5 admin endpoint. Deliberately under /admin (not the plan's literal
# /api/question-papers/ingest) — this is an admin-only action, identical
# in kind and auth to every ingestion endpoint above; /api/ implies
# nothing about permissions anywhere in this codebase, so using it here
# would be a new, inconsistent convention for one endpoint. Job-based, not
# synchronous, matching every one of the six existing ingestion stages —
# see QuestionPaperIngestionJob's own docstring for why this is a new
# dedicated table rather than reusing TestPaper.ingestion_status directly.

@router.post("/question-papers", response_model=QuestionPaperIngestionJobResponse, status_code=201)
async def create_question_paper_ingestion(
    question_pdf: UploadFile = File(...),
    solution_pdf: UploadFile = File(...),
    standard: str = Form(...),
    engine: str | None = Form(default=None),
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> QuestionPaperIngestionJobResponse:
    """Pairs, validates, and queues ingestion of a question-paper +
    answer-key/solutions PDF pair. Everything cheap and deterministic
    (file validation, the file_hash duplicate check, pairing) runs
    synchronously here, BEFORE any TestPaper/job row is created — a
    request that's fundamentally invalid never gets to burn a Celery run
    or leave a stray tracking row behind. Only once both checks pass does
    this create real rows and hand off to the (comparatively slow)
    extract/map/validate/persist pipeline.

    `engine`: explicit per-job choice ("local" | "gemini") — the "Extraction
    Engine" selector on the upload form (LOCAL_EXTRACTION_PIPELINE.md
    Phase 14). Falls back to `settings.document_extraction_engine` (the
    global default) when the admin doesn't pick one explicitly.
    """
    if standard not in STANDARDS:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "invalid_standard",
                "message": f"standard must be one of {STANDARDS}.",
                "field": "standard",
            },
        )

    resolved_engine = engine or get_settings().document_extraction_engine
    if resolved_engine not in QUESTION_PAPER_EXTRACTION_ENGINES:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "invalid_engine",
                "message": f"engine must be one of {QUESTION_PAPER_EXTRACTION_ENGINES}.",
                "field": "engine",
            },
        )

    q_contents = await question_pdf.read()
    s_contents = await solution_pdf.read()
    _validate_pdf_bytes(q_contents, "question_pdf")
    _validate_pdf_bytes(s_contents, "solution_pdf")

    q_filename = question_pdf.filename or "question_paper.pdf"
    s_filename = solution_pdf.filename or "answer_key_solutions.pdf"

    # --- Synchronous check 1: exact-file duplicate (Phase 1/2 decision #3,
    # Phase 10 fix) — reject-409 before anything else is created. ---
    q_hash = hashlib.sha256(q_contents).hexdigest()
    s_hash = hashlib.sha256(s_contents).hexdigest()
    duplicate = check_duplicate_source_documents(db, q_hash, s_hash)
    if duplicate is not None:
        matched_hash, which = duplicate
        existing_doc = db.query(SourceDocument).filter(SourceDocument.file_hash == matched_hash).first()
        existing_test_paper = (
            db.query(TestPaper)
            .filter(
                or_(
                    TestPaper.source_question_document_id == existing_doc.id,
                    TestPaper.source_solution_document_id == existing_doc.id,
                )
            )
            .first()
            if existing_doc is not None
            else None
        )
        raise HTTPException(
            status_code=409,
            detail={
                "code": "duplicate_source_document",
                "message": (
                    f"This exact file was already uploaded as {existing_doc.file_name!r}"
                    if existing_doc is not None
                    else "This exact file was already uploaded."
                ),
                "field": "question_pdf" if which == "question" else "solution_pdf",
                "existing_source_document_id": str(existing_doc.id) if existing_doc is not None else None,
                "existing_test_paper_id": str(existing_test_paper.id) if existing_test_paper is not None else None,
            },
        )

    # --- Synchronous check 2: pairing (plan §7 Phase 4) — content-sniffed,
    # not assumed from field names alone; also resolves which upload is
    # which regardless of which field the admin put which file in. ---
    pairing = pair_documents(
        q_filename, extract_text_layer(q_contents, 1), s_filename, extract_text_layer(s_contents, 1)
    )
    if pairing.outcome is not PairingOutcome.PAIRED:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "pairing_review_required",
                "message": "These two files could not be confidently paired as a question paper + its "
                           "answer key/solutions.",
                "reasons": pairing.reasons,
            },
        )

    files = [(q_filename, q_contents), (s_filename, s_contents)]
    question_filename, question_bytes = files[pairing.question_document_index]
    solution_filename, solution_bytes = files[pairing.solution_document_index]

    job_id = uuid.uuid4()
    storage.put_bytes(staging_key(job_id, "question"), question_bytes, "application/pdf")
    storage.put_bytes(staging_key(job_id, "solution"), solution_bytes, "application/pdf")

    # Placeholder — real parsed metadata (test_name, phase, etc.) overwrites
    # this once the job actually runs (persist_ingestion's update-mode, see
    # its own docstring). Not NULL-able on this model, so a real value is
    # needed even before extraction has run.
    test_paper = TestPaper(
        test_name=question_filename.rsplit(".", 1)[0],
        standard=standard,
        ingestion_status="uploaded",
    )
    db.add(test_paper)
    db.flush()

    job = QuestionPaperIngestionJob(
        id=job_id, test_paper_id=test_paper.id, status="queued",
        question_filename=question_filename, solution_filename=solution_filename,
        extraction_engine=resolved_engine,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    from workers.tasks import run_question_paper_ingestion

    async_result = run_question_paper_ingestion.delay(
        str(job.id), question_filename, solution_filename, str(admin.id)
    )
    job.celery_task_id = async_result.id
    db.commit()
    db.refresh(job)

    return _question_paper_job_response(job)


@router.post("/question-papers/{job_id}/retry", response_model=QuestionPaperIngestionJobResponse, status_code=201)
def retry_question_paper_ingestion(
    job_id: uuid.UUID,
    engine: str | None = None,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> QuestionPaperIngestionJobResponse:
    """LOCAL_EXTRACTION_PIPELINE.md Phase 10/12/14 — re-enqueues a failed or
    partial job as a brand-new job row (preserving the original's failure
    history, matching this table's own "retriable, failure-history-
    preserving" convention — see QuestionPaperIngestionJob's docstring),
    reusing the original's staged PDF bytes so the admin never re-uploads.

    `engine`: defaults to reusing the SAME engine the original job ran
    with — a retry only changes engines when the admin explicitly asks for
    that (Phase 14's own "only change engines if the admin explicitly
    creates/retries the job with a different engine" rule); it is never an
    automatic Local<->Gemini fallback.

    Disclosed, real limitation: this reprocesses the **whole** document
    again — it does not resume from already-persisted per-page results
    (the spec's own "ideally resuming..." is aspirational; whole-document
    retry is what's actually built).
    """
    original = db.get(QuestionPaperIngestionJob, job_id)
    if original is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such job."})
    if original.status not in ("failed", "partial"):
        raise HTTPException(
            status_code=400,
            detail={
                "code": "not_retryable",
                "message": f"Job status is {original.status!r} — only a failed or partial job can be retried.",
            },
        )
    if not original.question_filename or not original.solution_filename:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "missing_source_filenames",
                "message": "This job predates retry support and has no recorded source filenames.",
            },
        )

    resolved_engine = engine or original.extraction_engine
    if resolved_engine not in QUESTION_PAPER_EXTRACTION_ENGINES:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "invalid_engine",
                "message": f"engine must be one of {QUESTION_PAPER_EXTRACTION_ENGINES}.",
                "field": "engine",
            },
        )

    question_bytes = storage.get_bytes(staging_key(original.id, "question"))
    solution_bytes = storage.get_bytes(staging_key(original.id, "solution"))

    new_job_id = uuid.uuid4()
    storage.put_bytes(staging_key(new_job_id, "question"), question_bytes, "application/pdf")
    storage.put_bytes(staging_key(new_job_id, "solution"), solution_bytes, "application/pdf")

    new_job = QuestionPaperIngestionJob(
        id=new_job_id, test_paper_id=original.test_paper_id, status="queued",
        question_filename=original.question_filename, solution_filename=original.solution_filename,
        retried_from_job_id=original.id, extraction_engine=resolved_engine,
    )
    db.add(new_job)
    db.commit()
    db.refresh(new_job)

    from workers.tasks import run_question_paper_ingestion

    async_result = run_question_paper_ingestion.delay(
        str(new_job.id), original.question_filename, original.solution_filename, str(admin.id)
    )
    new_job.celery_task_id = async_result.id
    db.commit()
    db.refresh(new_job)

    return _question_paper_job_response(new_job)


@router.get("/question-papers", response_model=list[QuestionPaperIngestionJobResponse])
def list_question_paper_ingestion_jobs(
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> list[QuestionPaperIngestionJobResponse]:
    jobs = db.query(QuestionPaperIngestionJob).order_by(QuestionPaperIngestionJob.created_at.desc()).all()
    return [_question_paper_job_response(j) for j in jobs]


@router.get("/question-papers/{job_id}", response_model=QuestionPaperIngestionJobResponse)
def get_question_paper_ingestion_job(
    job_id: uuid.UUID,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> QuestionPaperIngestionJobResponse:
    job = db.get(QuestionPaperIngestionJob, job_id)
    if job is None:
        raise HTTPException(
            status_code=404, detail={"code": "not_found", "message": "No such question-paper ingestion job."}
        )
    return _question_paper_job_response(job)


# --- Question review (Phase 3, brought forward) ---

QUESTION_SUBJECTS = ("Physics", "Chemistry", "Botany", "Zoology")
QUESTION_DIFFICULTIES = ("easy", "medium", "hard")
QUESTION_STATUSES = ("pending_review", "approved", "rejected")

# Whitelisted so `sort_by` can never become an arbitrary-column/SQL-injection
# vector — only these columns are ever sortable from the query string.
QUESTION_SORT_COLUMNS = {
    "confidence": Question.confidence_score,
    "created_at": Question.created_at,
    "updated_at": Question.updated_at,
    "difficulty": Question.difficulty,
    "subject": Question.subject,
    "question_number": Question.source_question_number,
}


@router.get("/questions", response_model=PaginatedQuestions)
def list_questions(
    upload_id: uuid.UUID | None = Query(default=None),
    standard: str | None = Query(default=None),
    subject: str | None = Query(default=None),
    chapter: str | None = Query(default=None),
    topic: str | None = Query(default=None),
    difficulty: str | None = Query(default=None),
    status: str | None = Query(default=None),
    search: str | None = Query(default=None),
    tag: str | None = Query(default=None),
    # Question Bank (Phase 6): hidden by default, same convention as every
    # other soft-disable flag in this build — pass true to include retired
    # questions in the result set too (never "only retired").
    include_retired: bool = Query(default=False),
    # Filters to questions flagged by scripts/question_bank_integrity_audit.py
    # (seeded via scripts/seed_integrity_flags.py) — "flagged" or "resolved".
    # Not related to `status` above (approval workflow) — a question can be
    # status="approved" and integrity_status="flagged" at the same time.
    integrity_status: str | None = Query(default=None),
    # Explicit sort, e.g. for an admin manually working the pending_review
    # queue by a field other than the default confidence gate (see
    # QUESTION_SORT_COLUMNS for the allowed set). Omitted keeps the existing
    # default behavior below untouched.
    sort_by: str | None = Query(default=None),
    sort_dir: Literal["asc", "desc"] = Query(default="asc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> PaginatedQuestions:
    """The confidence-gated review queue (Architecture.md) — default sort is
    confidence_score ascending, using the ix_questions_status_confidence
    index (migration 0002) that was built for exactly this and unused until
    now. `sort_by`/`sort_dir` let an admin override that default (e.g. to
    work the pending_review queue oldest-first, or grouped by subject) —
    still just an ORDER BY on the same filtered set, nothing structural."""
    if sort_by is not None and sort_by not in QUESTION_SORT_COLUMNS:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "invalid_sort",
                "message": f"sort_by must be one of {sorted(QUESTION_SORT_COLUMNS)}",
                "field": "sort_by",
            },
        )

    query = db.query(Question)
    if upload_id is not None:
        query = query.filter(Question.upload_id == upload_id)
    if standard is not None:
        query = query.filter(Question.standard == standard)
    if subject is not None:
        query = query.filter(Question.subject == subject)
    if chapter is not None:
        query = query.filter(Question.chapter.ilike(f"%{chapter}%"))
    if topic is not None:
        query = query.filter(Question.topic.ilike(f"%{topic}%"))
    if difficulty is not None:
        query = query.filter(Question.difficulty == difficulty)
    if status is not None:
        query = query.filter(Question.status == status)
    if search is not None:
        query = query.filter(Question.stem_text.ilike(f"%{search}%"))
    if tag is not None:
        query = query.filter(Question.tags.any(tag))
    if not include_retired:
        query = query.filter(Question.is_retired.is_(False))
    if integrity_status is not None:
        query = query.filter(
            Question.extra["integrity_review"]["status"].astext == integrity_status
        )

    total = query.count()
    if sort_by is not None:
        # An explicit sort always wins — an admin who picked "difficulty" or
        # "created_at" wants that, regardless of the integrity-review subset
        # below.
        column = QUESTION_SORT_COLUMNS[sort_by]
        order = (column.desc() if sort_dir == "desc" else column.asc(),)
    elif integrity_status is not None:
        # confidence_score.asc() is meaningless for the integrity-review
        # subset — every flagged question already has high answer-key
        # confidence (that's exactly why the mismatch went unnoticed), so
        # group by source paper instead, letting an admin work through one
        # upload at a time.
        order = (Question.upload_id, Question.source_page_number, Question.source_question_number)
    else:
        order = (Question.confidence_score.asc(),)
    rows = (
        query.order_by(*order)
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return PaginatedQuestions(
        items=[_question_list_item(q) for q in rows], total=total, page=page, page_size=page_size
    )


@router.get("/questions/{question_id}", response_model=QuestionDetailResponse)
def get_question(
    question_id: uuid.UUID,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> QuestionDetailResponse:
    question = db.get(Question, question_id)
    if question is None:
        raise HTTPException(
            status_code=404, detail={"code": "not_found", "message": "No such question."}
        )
    return _question_detail_response(question)


@router.patch("/questions/{question_id}", response_model=QuestionDetailResponse)
def update_question(
    question_id: uuid.UUID,
    body: QuestionUpdate,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> QuestionDetailResponse:
    question = db.get(Question, question_id)
    if question is None:
        raise HTTPException(
            status_code=404, detail={"code": "not_found", "message": "No such question."}
        )

    if body.stem_text is not None:
        question.stem_text = body.stem_text
    if body.subject is not None:
        question.subject = body.subject
    if body.chapter is not None:
        question.chapter = body.chapter
    if body.topic is not None:
        question.topic = body.topic
    if body.difficulty is not None:
        question.difficulty = body.difficulty
    if body.estimated_time_seconds is not None:
        question.estimated_time_seconds = body.estimated_time_seconds
    if body.explanation is not None:
        extra = dict(question.extra or {})
        answer_key = dict(extra.get("answer_key") or {})
        answer_key["explanation"] = body.explanation
        extra["answer_key"] = answer_key
        question.extra = extra

    if body.options is not None:
        # Preserve each option's cropped image_url across this
        # delete-and-recreate by matching on order_index — OptionUpdate
        # has no image_url field at all (see its docstring) precisely so
        # a normal content edit can never silently clear a crop.
        image_url_by_order_index = {o.order_index: o.image_url for o in question.options if o.image_url}
        for opt in list(question.options):
            db.delete(opt)
        db.flush()
        for opt in body.options:
            db.add(
                Option(
                    question_id=question.id,
                    option_type=opt.option_type,
                    content=opt.content,
                    image_url=image_url_by_order_index.get(opt.order_index),
                    is_correct=opt.is_correct,
                    order_index=opt.order_index,
                    label=opt.label,
                )
            )

    # A pdf_ingest-origin or AI-Question-Studio-origin question has no AI
    # verification stage: pdf_ingest's answer comes from the deterministic
    # question<->answer-key mapping, and Studio's from the generation call
    # itself — neither goes through an independent solve. An Admin
    # reviewing + saving one here IS the human verification step, so record
    # it as such — this satisfies approve's verification gate WITHOUT
    # running a solver, and stays permanently distinguishable from an
    # AI-verified question (verification_version "manual-v1", extra.
    # verification.method "manual_admin_review"). Old vision-pipeline
    # questions are untouched — they keep going through
    # POST /admin/verification-jobs as before.
    extra_for_origin = question.extra or {}
    if (
        ("pdf_ingest" in extra_for_origin or "ai_question_studio" in extra_for_origin)
        and question.status in ("extracted", "draft", "pending_review")
    ):
        question.verification_status = "verified"
        question.verification_confidence = None
        question.verification_version = "manual-v1"
        question.verified_at = datetime.now(timezone.utc)
        extra = dict(question.extra or {})
        extra["verification"] = {
            **(extra.get("verification") or {}),
            "status": "verified",
            "method": "manual_admin_review",
            "verified_by": str(admin.id),
            "verified_at": datetime.now(timezone.utc).isoformat(),
            "reason": "Admin manually reviewed and confirmed this question in the review editor.",
        }
        question.extra = extra
        # Editing a not-yet-submitted Studio question is exactly the review
        # step — reuse "draft" here (rather than adding a third status) as
        # Phase 5's "admin has touched this" marker; still requires an
        # explicit submit-for-review to actually enter the pending_review
        # queue.
        if question.status == "extracted":
            question.status = "draft"

    log_admin_action(db, admin.id, "question.update", "question", str(question.id))
    db.commit()
    db.refresh(question)
    return _question_detail_response(question)


# --- AI Question Studio (Phase 5) ---


def _ai_question_studio_placeholder_image(question_id: uuid.UUID) -> str:
    """AI Question Studio questions have no source PDF page.
    Question.source_page_image_url is NOT NULL — 5 other pipeline services
    (classification/answer-key/validation/verification/unified) assume
    it's always a real, fetchable image, so this generates a small,
    clearly-labeled placeholder rather than loosening that constraint."""
    img = PILImage.new("RGB", (900, 220), color=(245, 245, 245))
    draw = ImageDraw.Draw(img)
    draw.text((24, 90), "AI Question Studio — no source page image", fill=(90, 90, 90))
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    key = storage.ai_question_studio_placeholder_key(str(question_id))
    storage.put_bytes(key, buffer.getvalue(), "image/png")
    return key


@router.post("/ai-question-studio/generate", response_model=GeneratedDraftPreview)
def generate_ai_question_draft(
    body: GenerateQuestionDraftRequest,
    admin: Profile = Depends(require_role("admin")),
) -> GeneratedDraftPreview:
    """Generates a candidate question — not persisted. The admin edits it
    client-side, then POSTs the (possibly edited) result to
    /ai-question-studio/drafts to actually save it."""
    if body.standard not in STANDARDS:
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_standard", "message": f"standard must be one of {STANDARDS}.", "field": "standard"},
        )
    draft, model = generate_question_draft(body.standard, body.subject, body.chapter, body.difficulty, body.topic)
    return GeneratedDraftPreview(
        stem_text=draft.stem_text,
        options=[GeneratedOptionPreview(content=o.content, is_correct=o.is_correct) for o in draft.options],
        explanation=draft.explanation,
        difficulty=draft.difficulty,
        model=model,
    )


@router.post("/ai-question-studio/drafts", response_model=QuestionDetailResponse, status_code=201)
def save_ai_question_draft(
    body: SaveQuestionDraftRequest,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> QuestionDetailResponse:
    """Persists a Studio draft as a real Question, status="extracted" —
    editing it afterward (PATCH /questions/{id}) flips it to "draft" and
    marks it manually verified (see update_question). Never auto-published:
    an explicit POST /questions/{id}/submit-for-review is still required to
    enter the real pending_review queue."""
    if body.standard not in STANDARDS:
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_standard", "message": f"standard must be one of {STANDARDS}.", "field": "standard"},
        )
    if sum(1 for o in body.options if o.is_correct) != 1:
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_options", "message": "Exactly one option must be marked correct.", "field": "options"},
        )

    question_id = uuid.uuid4()
    placeholder_key = _ai_question_studio_placeholder_image(question_id)
    question = Question(
        id=question_id,
        question_type="single_correct",
        subject=body.subject,
        chapter=body.chapter,
        topic=body.topic,
        difficulty=body.difficulty,
        standard=body.standard,
        stem_text=body.stem_text,
        source_page_image_url=placeholder_key,
        status="extracted",
        verification_status="unverified",
        extra={
            "ai_question_studio": {
                "generated_by_model": body.generated_by_model,
                "created_by": str(admin.id),
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
            "answer_key": {"explanation": body.explanation},
        },
    )
    db.add(question)
    db.flush()
    for i, opt in enumerate(body.options):
        db.add(
            Option(
                question_id=question.id, option_type="text", content=opt.content,
                is_correct=opt.is_correct, order_index=i,
            )
        )
    log_admin_action(db, admin.id, "question.ai_studio_create", "question", str(question.id))
    db.commit()
    db.refresh(question)
    return _question_detail_response(question)


@router.post("/questions/{question_id}/submit-for-review", response_model=QuestionDetailResponse)
def submit_question_for_review(
    question_id: uuid.UUID,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> QuestionDetailResponse:
    """Moves an AI Question Studio question from extracted/draft into the
    real, existing pending_review queue — the same queue every
    pipeline-extracted question already goes through. Never automatic."""
    question = db.get(Question, question_id)
    if question is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such question."})
    if question.status not in ("extracted", "draft"):
        raise HTTPException(
            status_code=400,
            detail={
                "code": "invalid_status",
                "message": f"Only an extracted/draft question can be submitted for review (current: {question.status}).",
            },
        )
    question.status = "pending_review"
    log_admin_action(db, admin.id, "question.submit_for_review", "question", str(question.id))
    db.commit()
    db.refresh(question)
    return _question_detail_response(question)


# --- Question Bank (Phase 6) ---


@router.post("/questions/{question_id}/retire", response_model=QuestionDetailResponse)
def retire_question(
    question_id: uuid.UUID,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> QuestionDetailResponse:
    """Soft-retirement only (Rules.md) — excluded from *new* test generation
    (Phase 7); any test that already references this question is untouched."""
    question = db.get(Question, question_id)
    if question is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such question."})
    question.is_retired = True
    log_admin_action(db, admin.id, "question.retire", "question", str(question.id))
    db.commit()
    db.refresh(question)
    return _question_detail_response(question)


@router.post("/questions/{question_id}/unretire", response_model=QuestionDetailResponse)
def unretire_question(
    question_id: uuid.UUID,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> QuestionDetailResponse:
    question = db.get(Question, question_id)
    if question is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such question."})
    question.is_retired = False
    log_admin_action(db, admin.id, "question.unretire", "question", str(question.id))
    db.commit()
    db.refresh(question)
    return _question_detail_response(question)


@router.get("/questions/{question_id}/usage", response_model=QuestionUsageResponse)
def get_question_usage(
    question_id: uuid.UUID,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> QuestionUsageResponse:
    """How many real tests/attempts this question is already part of — the
    context an admin needs before retiring one that's still in active use
    (retiring never breaks those tests; this is purely informational)."""
    question = db.get(Question, question_id)
    if question is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such question."})
    test_count = db.query(TestQuestion).filter(TestQuestion.question_id == question_id).count()
    attempt_answer_count = (
        db.query(AttemptAnswer).filter(AttemptAnswer.question_id == question_id).count()
    )
    return QuestionUsageResponse(test_count=test_count, attempt_answer_count=attempt_answer_count)


def _compute_discrimination(scored: list[tuple[bool, float]]) -> float | None:
    """Classic top-27%/bottom-27% item-discrimination index: how much
    better high-overall-scorers do on this specific question than
    low-overall-scorers. A well-discriminating question is one strong
    students get right and weak students get wrong; near-zero or negative
    means the question doesn't distinguish preparedness at all."""
    if len(scored) < 10:
        return None
    ranked = sorted(scored, key=lambda pair: pair[1], reverse=True)
    group_size = max(1, round(len(ranked) * 0.27))
    top, bottom = ranked[:group_size], ranked[-group_size:]
    top_accuracy = sum(1 for correct, _ in top if correct) / len(top)
    bottom_accuracy = sum(1 for correct, _ in bottom if correct) / len(bottom)
    return top_accuracy - bottom_accuracy


@router.get("/question-analytics", response_model=Page[QuestionAnalyticsItem])
def get_question_analytics(
    subject: str | None = Query(default=None),
    chapter: str | None = Query(default=None),
    difficulty: str | None = Query(default=None),
    params: PageParams = Depends(),
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> Page[QuestionAnalyticsItem]:
    """Per-question stats over real submitted-attempt data: times served,
    accuracy, average time, and a discrimination index. Only ever computed
    from attempts with status="submitted" — an in-progress attempt's
    partial answers would skew every one of these."""
    query = db.query(Question).filter(Question.status == "approved")
    if subject is not None:
        query = query.filter(Question.subject == subject)
    if chapter is not None:
        query = query.filter(Question.chapter.ilike(f"%{chapter}%"))
    if difficulty is not None:
        query = query.filter(Question.difficulty == difficulty)

    total = query.count()
    questions = query.order_by(Question.created_at.desc()).offset(params.offset).limit(params.page_size).all()
    question_ids = [q.id for q in questions]

    rows = (
        db.query(AttemptAnswer.question_id, AttemptAnswer.is_correct, AttemptAnswer.time_spent_seconds, Attempt.score)
        .join(Attempt, Attempt.id == AttemptAnswer.attempt_id)
        .filter(AttemptAnswer.question_id.in_(question_ids), Attempt.status == "submitted")
        .all()
        if question_ids
        else []
    )
    by_question: dict[uuid.UUID, list[tuple]] = defaultdict(list)
    for question_id, is_correct, time_spent, score in rows:
        by_question[question_id].append((is_correct, time_spent, float(score) if score is not None else None))

    items = []
    for q in questions:
        answers = by_question.get(q.id, [])
        answered = [a for a in answers if a[0] is not None]
        timed = [a[1] for a in answers if a[1] is not None]
        scored = [(a[0], a[2]) for a in answers if a[0] is not None and a[2] is not None]
        items.append(
            QuestionAnalyticsItem(
                id=str(q.id), stem_text=q.stem_text, subject=q.subject, chapter=q.chapter, difficulty=q.difficulty,
                times_served=len(answers),
                accuracy=(sum(1 for a in answered if a[0]) / len(answered)) if answered else None,
                average_time_seconds=(sum(timed) / len(timed)) if timed else None,
                discrimination=_compute_discrimination(scored),
            )
        )
    return Page(items=items, total=total, page=params.page, page_size=params.page_size)


@router.get("/question-analytics/coverage", response_model=list[ChapterCoverageItem])
def get_chapter_coverage(
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> list[ChapterCoverageItem]:
    """Which of Phase 3's managed chapters have too few approved questions.
    Matched by exact chapter-name equality against Question.chapter (the AI
    classification pipeline's free-text output) — a chapter whose approved
    questions happen to use different chapter-name spelling won't match
    here; that's the inherent limit of keeping the two systems separate
    (see Phase 3's scoping note), not a bug in this query."""
    chapters = db.query(Chapter).filter(Chapter.is_active.is_(True)).all()
    subjects_by_id = {s.id: s for s in db.query(Subject).all()}
    counts = dict(
        db.query(Question.chapter, func.count(Question.id))
        .filter(Question.status == "approved", Question.is_retired.is_(False))
        .group_by(Question.chapter)
        .all()
    )
    items = [
        ChapterCoverageItem(
            chapter_id=str(c.id), chapter_name=c.name,
            subject_name=subjects_by_id[c.subject_id].name if c.subject_id in subjects_by_id else None,
            approved_question_count=counts.get(c.name, 0),
            is_gap=counts.get(c.name, 0) < 5,
        )
        for c in chapters
    ]
    return sorted(items, key=lambda i: i.approved_question_count)


@router.post("/questions/{question_id}/options/{option_id}/crop-image", response_model=OptionResponse)
def crop_option_image(
    question_id: uuid.UUID,
    option_id: uuid.UUID,
    body: CropOptionImageRequest,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> OptionResponse:
    """The fix for the image-option asset-preservation gap: extraction only
    ever wrote an AI text description for option_type="image" (see
    app/ai_pipeline/prompts.py), never the actual structural formula/graphic.
    Nothing is auto-cropped or auto-detected here — an admin draws the exact
    rectangle in the UI over the question's already-stored source page image
    (source_page_image_url, which contains the real graphic; nothing was
    ever lost) and this endpoint only crops and stores exactly that rect.
    """
    question = db.get(Question, question_id)
    if question is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such question."})

    option = db.get(Option, option_id)
    if option is None or option.question_id != question.id:
        raise HTTPException(
            status_code=404, detail={"code": "not_found", "message": "No such option on this question."}
        )

    source_bytes = storage.get_bytes(question.source_page_image_url)
    source_image = PILImage.open(io.BytesIO(source_bytes))
    img_w, img_h = source_image.size

    x2, y2 = body.x + body.width, body.y + body.height
    if x2 > img_w or y2 > img_h:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "crop_out_of_bounds",
                "message": f"Crop rect ({body.x},{body.y},{x2},{y2}) exceeds the source image ({img_w}x{img_h}).",
            },
        )

    cropped = source_image.convert("RGB").crop((body.x, body.y, x2, y2))
    buffer = io.BytesIO()
    cropped.save(buffer, format="PNG")

    key = storage.option_image_key(str(question.id), str(option.id))
    storage.put_bytes(key, buffer.getvalue(), "image/png")

    option.image_url = key
    log_admin_action(db, admin.id, "question.crop_option_image", "question", str(question.id), {"option_id": str(option.id)})
    db.commit()
    db.refresh(option)
    return _option_response(option)


@router.post(
    "/questions/{question_id}/integrity-review/resolve", response_model=QuestionDetailResponse
)
def resolve_integrity_review(
    question_id: uuid.UUID,
    body: IntegrityReviewResolveRequest,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> QuestionDetailResponse:
    """Records an Admin's decision on a question flagged by
    scripts/question_bank_integrity_audit.py — never an automated rewrite
    (Rules.md: no confidence score is high enough to skip explicit Admin
    approval, and the same applies to correcting an existing answer key).

    This endpoint only *records* the decision. For resolution="corrected",
    the caller must first PATCH /questions/{id} to flip is_correct on the
    right option (and optionally correct the explanation text) — there is no
    second code path here that changes an option's correctness."""
    question = db.get(Question, question_id)
    if question is None:
        raise HTTPException(
            status_code=404, detail={"code": "not_found", "message": "No such question."}
        )
    extra = dict(question.extra or {})
    integrity_review = extra.get("integrity_review")
    if not integrity_review:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "not_flagged",
                "message": "This question has no integrity-review flag to resolve.",
            },
        )
    integrity_review = dict(integrity_review)
    integrity_review["status"] = "resolved"
    integrity_review["resolution"] = body.resolution
    integrity_review["resolution_notes"] = body.notes
    integrity_review["resolved_at"] = datetime.now(timezone.utc).isoformat()
    integrity_review["resolved_by_id"] = str(admin.id)
    integrity_review["resolved_by_email"] = admin.email
    extra["integrity_review"] = integrity_review
    question.extra = extra

    log_admin_action(
        db, admin.id, "question.integrity_review.resolve", "question", str(question.id),
        {"resolution": body.resolution},
    )
    db.commit()
    db.refresh(question)
    return _question_detail_response(question)


@router.post("/questions/{question_id}/approve", response_model=QuestionDetailResponse)
def approve_question(
    question_id: uuid.UUID,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> QuestionDetailResponse:
    """Publishing an approved question with no correct option marked would
    silently break scoring in Phase 4 (Memory.md) — refuse it here, at the
    one place that flips status to "approved", rather than trusting every
    future caller to remember.

    Also refuses to approve a question that hasn't independently verified
    as `verification_status == "verified"` (see
    app/ai_pipeline/verification_service.py) — this is the gate that
    prevents a question from becoming student-eligible "simply because
    extraction succeeded" (Memory.md's verification-architecture entry).
    Only affects still-pending_review questions; every already-approved
    question is untouched, since this endpoint never runs on them again."""
    question = db.get(Question, question_id)
    if question is None:
        raise HTTPException(
            status_code=404, detail={"code": "not_found", "message": "No such question."}
        )
    if not any(o.is_correct for o in question.options):
        raise HTTPException(
            status_code=400,
            detail={
                "code": "no_correct_option",
                "message": "Mark which option is correct before approving this question.",
                "field": "options",
            },
        )
    if question.verification_status != "verified":
        raise HTTPException(
            status_code=400,
            detail={
                "code": "not_verified",
                "message": (
                    f"This question's answer has not been independently verified "
                    f"(status: {question.verification_status}). Run a verification job "
                    f"(POST /admin/verification-jobs) before approving."
                ),
                "field": "verification_status",
            },
        )
    # Hard stop: a student's result page and mistake book render
    # extra["answer_key"]["explanation"] verbatim — approving a question
    # with none stored ships a blank explanation to students. The
    # pdf_ingest pipeline persists this now (4b-i); a legacy question that
    # genuinely has none must get one (backfill, or a re-ingest, or a
    # manual PATCH) before it can go student-eligible.
    if not _stored_explanation(question).strip():
        raise HTTPException(
            status_code=400,
            detail={
                "code": "no_explanation",
                "message": (
                    "This question has no explanation stored — a student would see a "
                    "blank explanation on their result page. Add one before approving."
                ),
                "field": "explanation",
            },
        )
    # Every corrupted question found in the live bank had already been
    # approved — none of the checks above ever looked at the text itself.
    # Checked against the CURRENT stored text, so a manual fix clears it.
    corruption = _content_corruption(question)
    if corruption:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "content_corrupted",
                "message": (
                    "This question's text looks corrupted (" + "; ".join(corruption) + "). "
                    "Fix the stem/options before approving — students would see it garbled."
                ),
                "field": "content",
            },
        )
    question.status = "approved"
    log_admin_action(db, admin.id, "question.approve", "question", str(question.id))
    db.commit()
    db.refresh(question)
    return _question_detail_response(question)


@router.post("/questions/{question_id}/reject", response_model=QuestionDetailResponse)
def reject_question(
    question_id: uuid.UUID,
    body: QuestionRejectRequest,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> QuestionDetailResponse:
    question = db.get(Question, question_id)
    if question is None:
        raise HTTPException(
            status_code=404, detail={"code": "not_found", "message": "No such question."}
        )
    question.status = "rejected"
    if body.reason:
        extra = dict(question.extra or {})
        extra["rejection_reason"] = body.reason
        question.extra = extra
    log_admin_action(db, admin.id, "question.reject", "question", str(question.id), {"reason": body.reason})
    db.commit()
    db.refresh(question)
    return _question_detail_response(question)


@router.post("/questions/bulk-approve", response_model=BulkApproveResponse)
def bulk_approve_questions(
    body: BulkApproveRequest,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> BulkApproveResponse:
    """Explicit, Admin-triggered batch approval — never automatic, never
    scheduled (Rules.md: "never auto-publish... without explicit Admin
    approval. No confidence score is high enough to skip this"). The Admin
    sets a threshold and MUST call this once with dry_run=true (the default)
    to see the count before a second, explicit dry_run=false call actually
    approves anything — this endpoint itself is the only thing that ever
    flips status to "approved" in bulk, and only when told to.

    Re-checks the same invariants approve_question already enforces (a
    correct option must be marked, the question must be independently
    verified, AND an explanation must be stored — a student's result page
    renders it) — anything that somehow doesn't satisfy all three is
    skipped and reported, never silently approved.
    """
    upload_id = uuid.UUID(body.upload_id) if body.upload_id else None

    query = db.query(Question).filter(
        Question.status == "pending_review",
        Question.confidence_score.isnot(None),
        Question.confidence_score >= body.confidence_threshold,
    )
    if upload_id is not None:
        query = query.filter(Question.upload_id == upload_id)
    candidates = query.all()

    has_correct_option = [q for q in candidates if any(o.is_correct for o in q.options)]
    skipped_no_correct_option = len(candidates) - len(has_correct_option)

    verified = [q for q in has_correct_option if q.verification_status == "verified"]
    skipped_not_verified = len(has_correct_option) - len(verified)

    with_explanation = [q for q in verified if _stored_explanation(q).strip()]
    skipped_no_explanation = len(verified) - len(with_explanation)

    approvable = [q for q in with_explanation if not _content_corruption(q)]
    skipped_content_corrupted = len(with_explanation) - len(approvable)

    if body.dry_run:
        sample_ids = [str(q.id) for q in approvable[:20]]
        return BulkApproveResponse(
            dry_run=True, count=len(approvable), sample_question_ids=sample_ids,
            skipped_no_correct_option=skipped_no_correct_option, skipped_not_verified=skipped_not_verified,
            skipped_no_explanation=skipped_no_explanation, skipped_content_corrupted=skipped_content_corrupted,
        )

    for q in approvable:
        q.status = "approved"
    log_admin_action(
        db, admin.id, "question.bulk_approve", "upload", str(upload_id) if upload_id else None,
        {"confidence_threshold": body.confidence_threshold, "count": len(approvable)},
    )
    db.commit()

    return BulkApproveResponse(
        dry_run=False, count=len(approvable), sample_question_ids=[],
        skipped_no_correct_option=skipped_no_correct_option, skipped_not_verified=skipped_not_verified,
        skipped_no_explanation=skipped_no_explanation, skipped_content_corrupted=skipped_content_corrupted,
    )


@router.get("/consent/pending", response_model=list[ConsentPendingItem])
def list_pending_consent(
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> list[ConsentPendingItem]:
    """Every minor's consent record, pending first — the manual-relay
    worklist for Admin until a real email provider is wired up (see
    Memory.md and app/auth/consent.py)."""
    records = (
        db.query(ConsentRecord)
        .join(Profile, Profile.id == ConsentRecord.student_id)
        .options(contains_eager(ConsentRecord.student))
        .order_by(ConsentRecord.status.asc(), ConsentRecord.created_at.desc())
        .all()
    )
    return [
        ConsentPendingItem(
            student_id=str(c.student_id),
            student_name=c.student.full_name,
            student_email=c.student.email,
            date_of_birth=c.student.date_of_birth,
            parent_email=c.parent_email,
            status=c.status,
            token_expires_at=c.token_expires_at,
        )
        for c in records
    ]


@router.post("/consent/{student_id}/resend", response_model=ConsentResendResponse)
def resend_consent_link(
    student_id: str,
    body: ConsentResendRequest,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> ConsentResendResponse:
    """Generates a fresh verification token/link for Admin to relay to the
    parent by hand (call, WhatsApp, forward — whatever's available; no
    automated send exists yet). Returns the raw link exactly once — after
    this call only its hash is stored, matching how the token itself is
    never persisted in the clear."""
    consent = db.query(ConsentRecord).filter_by(student_id=uuid.UUID(student_id)).one_or_none()
    if consent is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No consent record for this student."})

    if body.parent_email:
        consent.parent_email = body.parent_email
    if not consent.parent_email:
        raise HTTPException(
            status_code=400,
            detail={"code": "parent_email_required", "message": "Set a parent email before generating a link."},
        )

    raw_token, token_hash, expires_at = generate_token()
    consent.token_hash = token_hash
    consent.token_expires_at = expires_at
    consent.method = "email_link"
    log_admin_action(db, admin.id, "consent.resend", "consent_record", str(consent.id))
    db.commit()

    link = build_verification_link(raw_token)
    log_verification_link(consent.student.email, consent.parent_email, link)

    return ConsentResendResponse(verification_link=link, parent_email=consent.parent_email, expires_at=expires_at)


# --- Phase 5: pricing architecture — plan management (no admin UI yet, per
# Phase-Prompts.md; these endpoints are the "clean, editable structure"
# itself). Everything student-facing (GET /billing/plans, POST
# /billing/orders) already reads live from the `plans` table Phase 3 built
# — these just make editing that table an operational action instead of a
# script/SQL change.


def _admin_plan_response(plan) -> AdminPlanResponse:
    return AdminPlanResponse(
        code=plan.code, name=plan.name, price_inr=plan.price_inr, validity_days=plan.validity_days,
        features=plan.features or [], is_active=plan.is_active,
    )


@router.get("/plans", response_model=list[AdminPlanResponse])
def admin_list_plans(
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> list[AdminPlanResponse]:
    """Includes retired plans — GET /billing/plans (student-facing) does not."""
    return [_admin_plan_response(p) for p in list_all_plans(db)]


@router.post("/plans", response_model=AdminPlanResponse, status_code=201)
def admin_create_plan(
    body: CreatePlanRequest,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> AdminPlanResponse:
    try:
        plan = create_plan(
            db, code=body.code, name=body.name, price_inr=body.price_inr,
            validity_days=body.validity_days, features=body.features,
        )
    except DuplicatePlanCodeError as exc:
        raise HTTPException(status_code=409, detail={"code": "duplicate_plan_code", "message": str(exc)}) from exc
    # create_plan already committed (billing/service.py) — this is a
    # separate, immediately-following transaction, not atomic with it.
    log_admin_action(db, admin.id, "plan.create", "plan", plan.code)
    db.commit()
    return _admin_plan_response(plan)


@router.patch("/plans/{code}", response_model=AdminPlanResponse)
def admin_update_plan(
    code: str,
    body: UpdatePlanRequest,
    admin: Profile = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> AdminPlanResponse:
    try:
        plan = update_plan(
            db, code, name=body.name, price_inr=body.price_inr, validity_days=body.validity_days,
            features=body.features, is_active=body.is_active,
        )
    except PlanNotFoundError as exc:
        raise HTTPException(status_code=404, detail={"code": "plan_not_found", "message": str(exc)}) from exc
    # update_plan already committed (billing/service.py) — same caveat as
    # admin_create_plan above.
    log_admin_action(db, admin.id, "plan.update", "plan", plan.code)
    db.commit()
    return _admin_plan_response(plan)
