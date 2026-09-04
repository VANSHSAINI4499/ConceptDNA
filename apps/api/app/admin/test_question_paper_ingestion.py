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

from app.admin.router import create_question_paper_ingestion, get_question_paper_ingestion_job
from app.ai_pipeline.pdf_ingest.pairing import PairingOutcome, PairingResult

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
                question_pdf=_upload(), solution_pdf=_upload(), standard="11th", admin=_admin(), db=db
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
                question_pdf=_upload(), solution_pdf=_upload(), standard="11th", admin=_admin(), db=db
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
                standard="11th", admin=_admin(), db=db,
            )
        )

    added_types = [type(call.args[0]).__name__ for call in db.add.call_args_list]
    assert "TestPaper" in added_types
    assert "QuestionPaperIngestionJob" in added_types
    assert mock_task.delay.called
    assert result.status == "queued"
    # Both files staged to storage before the job was queued.
    assert mock_storage.put_bytes.call_count == 2


def test_get_job_404s_for_a_missing_job():
    db = MagicMock()
    db.get.return_value = None
    with pytest.raises(HTTPException) as exc_info:
        get_question_paper_ingestion_job(job_id=uuid.uuid4(), admin=_admin(), db=db)
    assert exc_info.value.status_code == 404
