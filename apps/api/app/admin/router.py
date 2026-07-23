import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.admin.schemas import ExtractionJobResponse, UploadResponse
from app.auth.models import Profile
from app.core import storage
from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import require_role
from app.questions.ingestion_models import ExtractionJob, Upload

router = APIRouter(prefix="/admin", tags=["admin"])

PDF_MAGIC = b"%PDF-"


def _job_response(job: ExtractionJob) -> ExtractionJobResponse:
    return ExtractionJobResponse(
        id=str(job.id),
        status=job.status,
        pages_total=job.pages_total,
        pages_done=job.pages_done,
        questions_extracted=job.questions_extracted,
        error_message=job.error_message,
        created_at=job.created_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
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
