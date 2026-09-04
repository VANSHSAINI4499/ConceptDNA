"""Coverage for the Celery-task orchestration (Phase 10.5). Same
MagicMock/SimpleNamespace, no-real-DB style as the rest of this app."""

import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.ai_pipeline.pdf_ingest.ingestion_job_service import (
    run_question_paper_ingestion_job,
    staging_key,
)


def _job():
    return SimpleNamespace(id=uuid.uuid4(), test_paper_id=uuid.uuid4(), status="queued", report=None,
                            error_message=None, finished_at=None)


def _test_paper(standard="11th"):
    return SimpleNamespace(id=uuid.uuid4(), standard=standard, ingestion_status="uploaded")


def test_raises_when_test_paper_is_missing():
    db = MagicMock()
    db.get.return_value = None
    with pytest.raises(RuntimeError, match="Missing test_paper"):
        run_question_paper_ingestion_job(
            db, _job(), question_filename="q.pdf", solution_filename="s.pdf", admin_id=uuid.uuid4()
        )


@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.persist_ingestion")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.load_existing_fingerprints", return_value=frozenset())
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.run_ingestion")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.storage")
def test_success_path_marks_job_succeeded_and_calls_persist(mock_storage, mock_run, mock_fps, mock_persist):
    db = MagicMock()
    test_paper = _test_paper()
    db.get.return_value = test_paper
    mock_storage.get_bytes.side_effect = [b"question-bytes", b"solution-bytes"]
    mock_run.return_value = SimpleNamespace(report={"success": True, "status": "completed", "total_questions": 180})

    job = _job()
    result = run_question_paper_ingestion_job(
        db, job, question_filename="q.pdf", solution_filename="s.pdf", admin_id=uuid.uuid4()
    )

    assert result == mock_run.return_value.report
    assert job.status == "succeeded"
    assert job.report == mock_run.return_value.report
    assert test_paper.ingestion_status == "processing"  # persist_ingestion (mocked) owns the final value
    assert mock_persist.called
    persist_kwargs = mock_persist.call_args.kwargs
    assert persist_kwargs["existing_test_paper_id"] == test_paper.id
    assert persist_kwargs["admin_selected_standard"] == "11th"


@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.persist_ingestion")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.load_existing_fingerprints", return_value=frozenset())
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.run_ingestion")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.storage")
def test_pairing_failure_inside_the_task_marks_job_failed_not_silently_succeeded(
    mock_storage, mock_run, mock_fps, mock_persist
):
    db = MagicMock()
    test_paper = _test_paper()
    db.get.return_value = test_paper
    mock_storage.get_bytes.side_effect = [b"question-bytes", b"solution-bytes"]
    mock_run.return_value = SimpleNamespace(
        report={"success": False, "status": "needs_review", "errors": ["pairing failed"]}
    )

    job = _job()
    result = run_question_paper_ingestion_job(
        db, job, question_filename="q.pdf", solution_filename="s.pdf", admin_id=uuid.uuid4()
    )

    assert result["success"] is False
    assert job.status == "failed"
    assert "pairing failed" in job.error_message
    assert test_paper.ingestion_status == "needs_review"
    assert mock_persist.called is False  # never persists on a failed run


def test_staging_key_is_stable_and_distinguishes_question_from_solution():
    job_id = uuid.uuid4()
    q_key = staging_key(job_id, "question")
    s_key = staging_key(job_id, "solution")
    assert q_key != s_key
    assert str(job_id) in q_key and str(job_id) in s_key
