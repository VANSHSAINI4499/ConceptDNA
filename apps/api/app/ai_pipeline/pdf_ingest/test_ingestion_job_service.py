"""Coverage for the Celery-task orchestration (Phase 10.5). Same
MagicMock/SimpleNamespace, no-real-DB style as the rest of this app."""

import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.ai_pipeline.pdf_ingest.ingestion_job_service import (
    GeminiJobExtractionEngine,
    LocalJobExtractionEngine,
    get_job_extraction_engine,
    run_question_paper_ingestion_job,
    staging_key,
)
from app.core.config import get_settings


def _job(extraction_engine="gemini"):
    return SimpleNamespace(id=uuid.uuid4(), test_paper_id=uuid.uuid4(), status="queued", report=None,
                            error_message=None, finished_at=None, extraction_engine=extraction_engine)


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


@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.persist_local_extraction")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.run_local_extraction")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.load_existing_fingerprints", return_value=frozenset())
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.storage")
def test_local_engine_succeeds_with_gemini_api_key_completely_unset(
    mock_storage, mock_fps, mock_run_local, mock_persist_local, monkeypatch,
):
    """LOCAL_EXTRACTION_PIPELINE.md Phase 14 — 'Local ML/OCR: MUST work with
    GEMINI_API_KEY completely unset... the local engine must never fail
    merely because the Gemini API key is missing.'"""
    # Dev's .env file has a real GEMINI_API_KEY, and pydantic-settings falls
    # back to it once the OS env var is merely deleted — set it to an
    # explicit empty string in the environment instead, which does override
    # the .env file value, to genuinely simulate "completely unset".
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()
    try:
        assert get_settings().gemini_api_key == ""

        db = MagicMock()
        test_paper = _test_paper()
        db.get.return_value = test_paper
        mock_storage.get_bytes.side_effect = [b"question-bytes", b"solution-bytes"]
        mock_run_local.return_value = SimpleNamespace(
            status="succeeded",
            question_document=SimpleNamespace(page_count=1),
            page_results=[SimpleNamespace(failed=False)],
            validation=SimpleNamespace(questions=[1], validated_count=1, flagged_count=0, duplicate_count=0),
            errors=[],
        )

        job = _job(extraction_engine="local")
        result = run_question_paper_ingestion_job(
            db, job, question_filename="q.pdf", solution_filename="s.pdf", admin_id=uuid.uuid4()
        )

        assert job.status == "succeeded"
        assert result["success"] is True
    finally:
        get_settings.cache_clear()


# LOCAL_EXTRACTION_PIPELINE.md Phase 14 — "Use: ExtractionEngineFactory or
# equivalent" / "The Celery task MUST NOT directly depend on either
# implementation." get_job_extraction_engine is that factory.


def test_factory_returns_local_engine_for_local():
    assert isinstance(get_job_extraction_engine("local"), LocalJobExtractionEngine)


def test_factory_returns_gemini_engine_for_gemini():
    assert isinstance(get_job_extraction_engine("gemini"), GeminiJobExtractionEngine)


def test_factory_rejects_an_unknown_engine_name():
    with pytest.raises(RuntimeError, match="Unknown extraction_engine"):
        get_job_extraction_engine("not-a-real-engine")


def test_staging_key_is_stable_and_distinguishes_question_from_solution():
    job_id = uuid.uuid4()
    q_key = staging_key(job_id, "question")
    s_key = staging_key(job_id, "solution")
    assert q_key != s_key
    assert str(job_id) in q_key and str(job_id) in s_key


# LOCAL_EXTRACTION_PIPELINE.md Phase 10/14 — job.extraction_engine == "local" branch.
# Same MagicMock/SimpleNamespace style; run_local_extraction/persist_local_extraction
# are mocked here since their own real behavior is covered by
# app/ai_pipeline/local_extraction/test_pipeline.py and test_persist.py.
# Routing reads the job's OWN extraction_engine field (a real, per-job,
# explicit admin choice) — never the global default setting, which only
# supplies what a NEW job is pre-filled with at creation time.


@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.persist_local_extraction")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.run_local_extraction")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.load_existing_fingerprints", return_value=frozenset())
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.storage")
def test_local_engine_success_path_persists_and_marks_succeeded(
    mock_storage, mock_fps, mock_run_local, mock_persist_local,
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

    job = _job(extraction_engine="local")
    result = run_question_paper_ingestion_job(
        db, job, question_filename="q.pdf", solution_filename="s.pdf", admin_id=uuid.uuid4()
    )

    assert job.status == "succeeded"
    assert job.page_count == 1
    assert job.pages_done == 1
    assert result["total_questions"] == 2
    assert mock_persist_local.called
    mock_run_local.assert_called_once()


@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.persist_local_extraction")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.run_local_extraction")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.load_existing_fingerprints", return_value=frozenset())
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.storage")
def test_local_engine_partial_status_is_not_treated_as_failure(
    mock_storage, mock_fps, mock_run_local, mock_persist_local,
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

    job = _job(extraction_engine="local")
    run_question_paper_ingestion_job(
        db, job, question_filename="q.pdf", solution_filename="s.pdf", admin_id=uuid.uuid4()
    )

    assert job.status == "partial"
    assert job.pages_done == 1
    assert mock_persist_local.called  # a partial run still persists whatever succeeded


@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.persist_local_extraction")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.run_local_extraction")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.persist_ingestion")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.run_ingestion")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.load_existing_fingerprints", return_value=frozenset())
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.storage")
def test_local_engine_failed_status_marks_job_failed_and_skips_persist(
    mock_storage, mock_fps, mock_run_gemini, mock_persist_gemini, mock_run_local, mock_persist_local,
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

    job = _job(extraction_engine="local")
    run_question_paper_ingestion_job(
        db, job, question_filename="q.pdf", solution_filename="s.pdf", admin_id=uuid.uuid4()
    )

    assert job.status == "failed"
    assert test_paper.ingestion_status == "needs_review"
    assert not mock_persist_local.called
    # LOCAL_EXTRACTION_PIPELINE.md Phase 14 — a failed local run must stay
    # failed, never silently retried against Gemini.
    assert not mock_run_gemini.called
    assert not mock_persist_gemini.called


@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.persist_local_extraction")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.run_local_extraction")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.persist_ingestion")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.run_ingestion")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.load_existing_fingerprints", return_value=frozenset())
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.storage")
def test_gemini_engine_failed_status_marks_job_failed_and_never_falls_back_to_local(
    mock_storage, mock_fps, mock_run_gemini, mock_persist_gemini, mock_run_local, mock_persist_local,
):
    db = MagicMock()
    test_paper = _test_paper()
    db.get.return_value = test_paper
    mock_storage.get_bytes.side_effect = [b"question-bytes", b"solution-bytes"]
    mock_run_gemini.return_value = SimpleNamespace(
        report={"success": False, "status": "needs_review", "errors": ["pairing failed"]}
    )

    job = _job(extraction_engine="gemini")
    run_question_paper_ingestion_job(
        db, job, question_filename="q.pdf", solution_filename="s.pdf", admin_id=uuid.uuid4()
    )

    assert job.status == "failed"
    assert not mock_persist_gemini.called
    # LOCAL_EXTRACTION_PIPELINE.md Phase 14 — a failed Gemini run must stay
    # failed, never silently retried against the local pipeline.
    assert not mock_run_local.called
    assert not mock_persist_local.called


@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.persist_local_extraction")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.run_local_extraction")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.persist_ingestion")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.run_ingestion")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.load_existing_fingerprints", return_value=frozenset())
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.storage")
def test_gemini_engine_job_never_calls_the_local_pipeline(
    mock_storage, mock_fps, mock_run_gemini, mock_persist_gemini, mock_run_local, mock_persist_local,
):
    """LOCAL_EXTRACTION_PIPELINE.md Phase 14 — no automatic Local<->Gemini
    fallback in either direction: a job stored with extraction_engine=
    "gemini" must never touch the local pipeline, even though both are
    always importable in the same process."""
    db = MagicMock()
    test_paper = _test_paper()
    db.get.return_value = test_paper
    mock_storage.get_bytes.side_effect = [b"question-bytes", b"solution-bytes"]
    mock_run_gemini.return_value = SimpleNamespace(report={"success": True, "status": "completed"})

    job = _job(extraction_engine="gemini")
    run_question_paper_ingestion_job(
        db, job, question_filename="q.pdf", solution_filename="s.pdf", admin_id=uuid.uuid4()
    )

    assert mock_run_gemini.called
    assert not mock_run_local.called
    assert not mock_persist_local.called


@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.persist_local_extraction")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.run_local_extraction")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.persist_ingestion")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.run_ingestion")
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.load_existing_fingerprints", return_value=frozenset())
@patch("app.ai_pipeline.pdf_ingest.ingestion_job_service.storage")
def test_local_engine_job_never_calls_the_gemini_pipeline(
    mock_storage, mock_fps, mock_run_gemini, mock_persist_gemini, mock_run_local, mock_persist_local,
):
    db = MagicMock()
    test_paper = _test_paper()
    db.get.return_value = test_paper
    mock_storage.get_bytes.side_effect = [b"question-bytes", b"solution-bytes"]
    mock_run_local.return_value = SimpleNamespace(
        status="succeeded", question_document=SimpleNamespace(page_count=1),
        page_results=[SimpleNamespace(failed=False)],
        validation=SimpleNamespace(questions=[1], validated_count=1, flagged_count=0, duplicate_count=0),
        errors=[],
    )

    job = _job(extraction_engine="local")
    run_question_paper_ingestion_job(
        db, job, question_filename="q.pdf", solution_filename="s.pdf", admin_id=uuid.uuid4()
    )

    assert mock_run_local.called
    assert not mock_run_gemini.called
    assert not mock_persist_gemini.called
