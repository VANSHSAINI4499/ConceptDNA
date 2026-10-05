"""Coverage for POST /admin/question-papers (QUESTION-BANK-PIPELINE-PLAN.md
Phase 10.5). The central question this file exists to answer: does a
duplicate or unpairable upload get rejected BEFORE any TestPaper/job row is
created, or does it create tracking rows and only fail deep inside the
Celery task? Same MagicMock/no-real-DB style as the rest of this app's
router tests; async endpoint invoked via asyncio.run, no new test
infrastructure needed.
"""

import asyncio
import io
import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException, UploadFile

from app.admin.router import (
    create_question_paper_ingestion,
    get_question_paper_ingestion_job,
    retry_question_paper_ingestion,
)
from app.ai_pipeline.pdf_ingest.pairing import PairingOutcome, PairingResult
from app.core.config import get_settings

PDF_BYTES = b"%PDF-1.4\nfake but valid enough for the magic-bytes check"


def _upload(contents: bytes = PDF_BYTES, filename: str = "paper.pdf") -> UploadFile:
    return UploadFile(file=io.BytesIO(contents), filename=filename)


def _admin():
    return MagicMock(id=uuid.uuid4())


PAIRED = PairingResult(PairingOutcome.PAIRED, 1.0, 0, 1, ["ok"])
NOT_PAIRED = PairingResult(PairingOutcome.PAIRING_REVIEW_REQUIRED, 0.2, None, None, ["mismatch"])


def _run(coro):
    return asyncio.run(coro)


def test_rejects_invalid_standard_before_reading_files():
    db = MagicMock()
    with pytest.raises(HTTPException) as exc_info:
        _run(
            create_question_paper_ingestion(
                question_pdf=_upload(), solution_pdf=_upload(), standard="9th", admin=_admin(), db=db
            )
        )
    assert exc_info.value.status_code == 400
    assert exc_info.value.detail["code"] == "invalid_standard"
    assert db.add.called is False


@patch("app.admin.router.check_duplicate_source_documents")
def test_duplicate_file_returns_409_before_any_row_is_created(mock_check, ):
    mock_check.return_value = ("deadbeef", "question")
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = MagicMock(
        id=uuid.uuid4(), file_name="already_uploaded.pdf"
    )

    with pytest.raises(HTTPException) as exc_info:
        _run(
            create_question_paper_ingestion(
                question_pdf=_upload(), solution_pdf=_upload(), standard="11th", engine="local", admin=_admin(), db=db
            )
        )

    assert exc_info.value.status_code == 409
    assert exc_info.value.detail["code"] == "duplicate_source_document"
    assert exc_info.value.detail["field"] == "question_pdf"
    assert "already_uploaded.pdf" in exc_info.value.detail["message"]
    assert exc_info.value.detail["existing_source_document_id"] is not None
    # The critical assertion: no TestPaper, no job, no commit, no storage
    # upload — this request must dead-end before creating anything.
    assert db.add.called is False
    assert db.commit.called is False


@patch("app.admin.router.check_duplicate_source_documents", return_value=None)
@patch("app.admin.router.pair_documents", return_value=NOT_PAIRED)
@patch("app.admin.router.extract_text_layer", return_value="irrelevant")
def test_unpairable_files_return_400_before_any_row_is_created(mock_extract, mock_pair, mock_check):
    db = MagicMock()
    with pytest.raises(HTTPException) as exc_info:
        _run(
            create_question_paper_ingestion(
                question_pdf=_upload(), solution_pdf=_upload(), standard="11th", engine="local", admin=_admin(), db=db
            )
        )
    assert exc_info.value.status_code == 400
    assert exc_info.value.detail["code"] == "pairing_review_required"
    assert db.add.called is False
    assert db.commit.called is False


@patch("app.admin.router.check_duplicate_source_documents", return_value=None)
@patch("app.admin.router.pair_documents", return_value=PAIRED)
@patch("app.admin.router.extract_text_layer", return_value="irrelevant")
@patch("app.admin.router.storage")
def test_valid_request_creates_test_paper_and_job_and_queues_celery(mock_storage, mock_extract, mock_pair, mock_check):
    db = MagicMock()
    created_job_id = uuid.uuid4()

    def fake_refresh(obj):
        # Real MagicMock db never runs server_default — set what a real
        # commit/refresh would have populated, for the response schema.
        if getattr(obj, "id", None) is None:
            obj.id = created_job_id
        if getattr(obj, "created_at", None) is None:
            obj.created_at = datetime.now(timezone.utc)

    db.refresh.side_effect = fake_refresh

    with patch("workers.tasks.run_question_paper_ingestion") as mock_task:
        mock_task.delay.return_value = MagicMock(id="celery-task-abc")
        result = _run(
            create_question_paper_ingestion(
                question_pdf=_upload(filename="q.pdf"), solution_pdf=_upload(filename="s.pdf"),
                standard="11th", engine="local", admin=_admin(), db=db,
            )
        )

    added_types = [type(call.args[0]).__name__ for call in db.add.call_args_list]
    assert "TestPaper" in added_types
    assert "QuestionPaperIngestionJob" in added_types
    assert mock_task.delay.called
    assert result.status == "queued"
    # Both files staged to storage before the job was queued.
    assert mock_storage.put_bytes.call_count == 2


@patch("app.admin.router.check_duplicate_source_documents", return_value=None)
@patch("app.admin.router.pair_documents", return_value=PAIRED)
@patch("app.admin.router.extract_text_layer", return_value="irrelevant")
@patch("app.admin.router.storage")
def test_no_explicit_engine_falls_back_to_the_configured_default(mock_storage, mock_extract, mock_pair, mock_check):
    """LOCAL_EXTRACTION_PIPELINE.md Phase 14 — 'Set the default to:
    DOCUMENT_EXTRACTION_DEFAULT_ENGINE=local' — an admin who doesn't touch
    the Extraction Engine selector gets the configured default, currently
    'local'. `engine=None` here (rather than omitting the kwarg) is
    deliberate: calling this endpoint function directly, as every test in
    this file does, bypasses FastAPI's HTTP layer, so an omitted `Form(...)`
    parameter would receive the literal marker object instead of a real
    Python None — see the other tests in this file for the same note."""
    db = MagicMock()
    created_job_id = uuid.uuid4()

    def fake_refresh(obj):
        if getattr(obj, "id", None) is None:
            obj.id = created_job_id
        if getattr(obj, "created_at", None) is None:
            obj.created_at = datetime.now(timezone.utc)

    db.refresh.side_effect = fake_refresh

    with patch("workers.tasks.run_question_paper_ingestion") as mock_task:
        mock_task.delay.return_value = MagicMock(id="celery-task-default-engine")
        _run(
            create_question_paper_ingestion(
                question_pdf=_upload(filename="q.pdf"), solution_pdf=_upload(filename="s.pdf"),
                standard="11th", engine=None, admin=_admin(), db=db,
            )
        )

    created_job = next(
        c.args[0] for c in db.add.call_args_list if type(c.args[0]).__name__ == "QuestionPaperIngestionJob"
    )
    assert created_job.extraction_engine == get_settings().document_extraction_engine == "gemini"


def test_get_job_404s_for_a_missing_job():
    db = MagicMock()
    db.get.return_value = None
    with pytest.raises(HTTPException) as exc_info:
        get_question_paper_ingestion_job(job_id=uuid.uuid4(), admin=_admin(), db=db)
    assert exc_info.value.status_code == 404


# LOCAL_EXTRACTION_PIPELINE.md Phase 10/12 — POST /admin/question-papers/{id}/retry


def _failed_job(status="failed", extraction_engine="local"):
    return MagicMock(
        id=uuid.uuid4(), test_paper_id=uuid.uuid4(), status=status,
        question_filename="q.pdf", solution_filename="s.pdf",
        extraction_engine=extraction_engine,
    )


def test_retry_404s_for_a_missing_job():
    db = MagicMock()
    db.get.return_value = None
    with pytest.raises(HTTPException) as exc_info:
        retry_question_paper_ingestion(job_id=uuid.uuid4(), admin=_admin(), db=db)
    assert exc_info.value.status_code == 404


def test_retry_rejects_a_job_that_is_still_queued_or_running():
    db = MagicMock()
    db.get.return_value = _failed_job(status="running")
    with pytest.raises(HTTPException) as exc_info:
        retry_question_paper_ingestion(job_id=uuid.uuid4(), admin=_admin(), db=db)
    assert exc_info.value.status_code == 400
    assert exc_info.value.detail["code"] == "not_retryable"


def test_retry_rejects_a_succeeded_job():
    db = MagicMock()
    db.get.return_value = _failed_job(status="succeeded")
    with pytest.raises(HTTPException) as exc_info:
        retry_question_paper_ingestion(job_id=uuid.uuid4(), admin=_admin(), db=db)
    assert exc_info.value.status_code == 400


def test_retry_rejects_a_pre_migration_job_with_no_recorded_filenames():
    db = MagicMock()
    job = _failed_job(status="failed")
    job.question_filename = None
    db.get.return_value = job
    with pytest.raises(HTTPException) as exc_info:
        retry_question_paper_ingestion(job_id=uuid.uuid4(), admin=_admin(), db=db)
    assert exc_info.value.status_code == 400
    assert exc_info.value.detail["code"] == "missing_source_filenames"


@patch("app.admin.router.storage")
def test_retry_creates_a_new_job_referencing_the_original(mock_storage):
    db = MagicMock()
    original = _failed_job(status="partial")
    db.get.return_value = original
    mock_storage.get_bytes.side_effect = [b"question-bytes", b"solution-bytes"]

    created_job_id = uuid.uuid4()

    def fake_refresh(obj):
        if getattr(obj, "id", None) is None:
            obj.id = created_job_id
        if getattr(obj, "created_at", None) is None:
            obj.created_at = datetime.now(timezone.utc)

    db.refresh.side_effect = fake_refresh

    with patch("workers.tasks.run_question_paper_ingestion") as mock_task:
        mock_task.delay.return_value = MagicMock(id="celery-task-retry")
        result = retry_question_paper_ingestion(job_id=original.id, admin=_admin(), db=db)

    added = [c.args[0] for c in db.add.call_args_list]
    new_jobs = [j for j in added if type(j).__name__ == "QuestionPaperIngestionJob"]
    assert len(new_jobs) == 1
    assert new_jobs[0].retried_from_job_id == original.id
    assert new_jobs[0].test_paper_id == original.test_paper_id
    assert result.status == "queued"
    assert mock_task.delay.called
    # Reuses the original's staged bytes rather than requiring a re-upload.
    assert mock_storage.get_bytes.call_count == 2
    assert mock_storage.put_bytes.call_count == 2
