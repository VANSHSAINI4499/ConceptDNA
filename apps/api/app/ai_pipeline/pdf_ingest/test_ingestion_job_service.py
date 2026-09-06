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


def _test_paper(standard="11th", total_questions=None):
    return SimpleNamespace(
        id=uuid.uuid4(), standard=standard, ingestion_status="uploaded", total_questions=total_questions,
    )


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


# LOCAL_EXTRACTION_PIPELINE.md Phase 10 — DOCUMENT_EXTRACTION_ENGINE=local branch.
# Same MagicMock/SimpleNamespace style; run_local_extraction/persist_local_extraction
# are mocked here since their own real behavior is covered by
# app/ai_pipeline/local_extraction/test_pipeline.py and test_persist.py.


def _local_settings():
    return SimpleNamespace(document_extraction_engine="local")


@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.persist_local_extraction")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.run_local_extraction")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.get_settings", side_effect=_local_settings)
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.load_existing_fingerprints", return_value=frozenset())
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.storage")
def test_local_engine_success_path_persists_and_marks_succeeded(
    mock_storage, mock_fps, mock_settings, mock_run_local, mock_persist_local,
):
    db = MagicMock()
    test_paper = _test_paper()
    db.get.return_value = test_paper
    mock_storage.get_bytes.side_effect = [b"question-bytes", b"solution-bytes"]

    validation = SimpleNamespace(questions=[1, 2], validated_count=2, flagged_count=0, duplicate_count=0)
    mock_run_local.return_value = SimpleNamespace(
        status="succeeded",
        question_document=SimpleNamespace(page_count=1),
        page_results=[SimpleNamespace(failed=False)],
        validation=validation,
        errors=[],
    )

    job = _job()
    result = run_question_paper_ingestion_job(
        db, job, question_filename="q.pdf", solution_filename="s.pdf", admin_id=uuid.uuid4()
    )

    assert job.status == "succeeded"
    assert job.page_count == 1
    assert job.pages_done == 1
    assert result["total_questions"] == 2
    assert mock_persist_local.called


@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.persist_local_extraction")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.run_local_extraction")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.get_settings", side_effect=_local_settings)
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.load_existing_fingerprints", return_value=frozenset())
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.storage")
def test_local_engine_partial_status_is_not_treated_as_failure(
    mock_storage, mock_fps, mock_settings, mock_run_local, mock_persist_local,
):
    db = MagicMock()
    test_paper = _test_paper()
    db.get.return_value = test_paper
    mock_storage.get_bytes.side_effect = [b"question-bytes", b"solution-bytes"]

    validation = SimpleNamespace(questions=[1], validated_count=1, flagged_count=0, duplicate_count=0)
    mock_run_local.return_value = SimpleNamespace(
        status="partial",
        question_document=SimpleNamespace(page_count=2),
        page_results=[SimpleNamespace(failed=False), SimpleNamespace(failed=True)],
        validation=validation,
        errors=[SimpleNamespace(message="Page 2: something went wrong")],
    )

    job = _job()
    run_question_paper_ingestion_job(
        db, job, question_filename="q.pdf", solution_filename="s.pdf", admin_id=uuid.uuid4()
    )

    assert job.status == "partial"
    assert job.pages_done == 1
    assert mock_persist_local.called  # a partial run still persists whatever succeeded


@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.persist_local_extraction")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.run_local_extraction")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.get_settings", side_effect=_local_settings)
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.load_existing_fingerprints", return_value=frozenset())
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.storage")
def test_local_engine_failed_status_marks_job_failed_and_skips_persist(
    mock_storage, mock_fps, mock_settings, mock_run_local, mock_persist_local,
):
    db = MagicMock()
    test_paper = _test_paper()
    db.get.return_value = test_paper
    mock_storage.get_bytes.side_effect = [b"question-bytes", b"solution-bytes"]

    validation = SimpleNamespace(questions=[], validated_count=0, flagged_count=0, duplicate_count=0)
    mock_run_local.return_value = SimpleNamespace(
        status="failed",
        question_document=SimpleNamespace(page_count=0),
        page_results=[],
        validation=validation,
        errors=[SimpleNamespace(message="Could not open PDF")],
    )

    job = _job()
    run_question_paper_ingestion_job(
        db, job, question_filename="q.pdf", solution_filename="s.pdf", admin_id=uuid.uuid4()
    )

    assert job.status == "failed"
    assert test_paper.ingestion_status == "needs_review"
    assert not mock_persist_local.called
