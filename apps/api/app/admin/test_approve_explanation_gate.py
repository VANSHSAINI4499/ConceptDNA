"""The explanation-presence hard stop on the two approval endpoints
(added alongside 4b-i). A student's result page and mistake book render
extra["answer_key"]["explanation"] verbatim — a question with none stored
must never become student-eligible. Same MagicMock/no-real-DB style as
test_question_paper_ingestion.py: the router function is called directly.
"""

import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from app.admin.router import (
    _question_detail_response,
    approve_question,
    bulk_approve_questions,
    update_question,
)
from app.admin.schemas import BulkApproveRequest, QuestionUpdate


def _option(correct: bool, order_index: int = 1, content: str = "newton"):
    return MagicMock(is_correct=correct, order_index=order_index, content=content)


def _question(*, explanation, verified=True, correct_option=True, confidence=0.95, stem="The SI unit of force is", contents=None):
    q = MagicMock()
    q.id = uuid.uuid4()
    q.stem_text = stem
    contents = contents or ["newton", "joule", "watt", "pascal"]
    q.options = [_option(correct_option and i == 0, i + 1, c) for i, c in enumerate(contents)]
    q.verification_status = "verified" if verified else "unverified"
    q.confidence_score = confidence
    q.extra = {"answer_key": {"explanation": explanation}} if explanation is not None else {}
    return q


def test_approve_rejected_when_no_explanation_stored():
    db = MagicMock()
    db.get.return_value = _question(explanation="")
    with pytest.raises(HTTPException) as exc:
        approve_question(question_id=uuid.uuid4(), admin=MagicMock(), db=db)
    assert exc.value.status_code == 400
    assert exc.value.detail["code"] == "no_explanation"
    assert db.commit.called is False


def test_approve_rejected_when_explanation_is_only_whitespace():
    db = MagicMock()
    db.get.return_value = _question(explanation="   \n  ")
    with pytest.raises(HTTPException) as exc:
        approve_question(question_id=uuid.uuid4(), admin=MagicMock(), db=db)
    assert exc.value.detail["code"] == "no_explanation"


def test_approve_rejected_when_extra_has_no_answer_key_block_at_all():
    db = MagicMock()
    db.get.return_value = _question(explanation=None)
    with pytest.raises(HTTPException) as exc:
        approve_question(question_id=uuid.uuid4(), admin=MagicMock(), db=db)
    assert exc.value.detail["code"] == "no_explanation"


def test_approve_passes_the_explanation_gate_when_one_is_stored():
    db = MagicMock()
    q = _question(explanation="Because momentum is conserved, option (2) follows.")
    db.get.return_value = q
    try:
        approve_question(question_id=uuid.uuid4(), admin=MagicMock(), db=db)
    except HTTPException as exc:  # pragma: no cover - would be a real failure
        pytest.fail(f"approval was blocked at a gate: {exc.detail}")
    except Exception:
        pass  # serializing the response against a MagicMock question is out of scope
    assert q.status == "approved"
    assert db.commit.called is True


def test_approve_explanation_gate_runs_after_the_verification_gate():
    """An unverified question still fails on verification first — the new
    gate never masks the existing one."""
    db = MagicMock()
    db.get.return_value = _question(explanation="", verified=False)
    with pytest.raises(HTTPException) as exc:
        approve_question(question_id=uuid.uuid4(), admin=MagicMock(), db=db)
    assert exc.value.detail["code"] == "not_verified"


def _bulk_db(candidates):
    db = MagicMock()
    db.query.return_value.filter.return_value.all.return_value = candidates
    return db


def test_bulk_approve_skips_and_counts_questions_with_no_explanation():
    with_expl = _question(explanation="A real worked solution.")
    without_expl = _question(explanation="")
    db = _bulk_db([with_expl, without_expl])

    result = bulk_approve_questions(
        body=BulkApproveRequest(confidence_threshold=0.8, dry_run=False), admin=MagicMock(), db=db
    )
    assert result.count == 1
    assert result.skipped_no_explanation == 1
    assert with_expl.status == "approved"
    assert without_expl.status != "approved"


def test_bulk_approve_dry_run_reports_the_no_explanation_count_without_approving():
    cands = [_question(explanation="ok"), _question(explanation=""), _question(explanation="  ")]
    db = _bulk_db(cands)

    result = bulk_approve_questions(
        body=BulkApproveRequest(confidence_threshold=0.8, dry_run=True), admin=MagicMock(), db=db
    )
    assert result.dry_run is True
    assert result.count == 1
    assert result.skipped_no_explanation == 2
    assert all(q.status != "approved" for q in cands)
    assert db.commit.called is False


def test_approve_rejected_when_stored_text_is_corrupted():
    db = MagicMock()
    db.get.return_value = _question(
        explanation="ok", contents=["( ) 1 2 mg h h +", "joule", "watt", "pascal"]
    )
    with pytest.raises(HTTPException) as exc:
        approve_question(question_id=uuid.uuid4(), admin=MagicMock(), db=db)
    assert exc.value.detail["code"] == "content_corrupted"
    assert "option 1" in exc.value.detail["message"]
    assert db.commit.called is False


def test_approve_rejected_when_stem_has_pua_glyph():
    db = MagicMock()
    db.get.return_value = _question(explanation="ok", stem="Match List I with List II d - d  bonding")
    with pytest.raises(HTTPException) as exc:
        approve_question(question_id=uuid.uuid4(), admin=MagicMock(), db=db)
    assert exc.value.detail["code"] == "content_corrupted"


def test_bulk_approve_skips_and_counts_corrupted_questions():
    clean = _question(explanation="ok")
    corrupted = _question(explanation="ok", stem="Out of  4 XeF ,  4 SF and  4 SiF , which is tetrahedral?")
    db = _bulk_db([clean, corrupted])

    result = bulk_approve_questions(
        body=BulkApproveRequest(confidence_threshold=0.8, dry_run=False), admin=MagicMock(), db=db
    )
    assert result.count == 1
    assert result.skipped_content_corrupted == 1
    assert clean.status == "approved"
    assert corrupted.status != "approved"


def _detail_question(extra):
    q = MagicMock()
    q.id = uuid.uuid4()
    q.extra = extra
    q.options = []
    for attr in (
        "upload_id", "source_page_number", "source_question_number", "question_number", "chapter", "topic",
        "difficulty", "estimated_time_seconds", "confidence_score", "extraction_confidence",
        "classification_confidence", "validation_confidence", "answer_key_confidence",
        "extraction_model", "verification_confidence", "verification_version", "verified_at",
        "structured_content",
    ):
        setattr(q, attr, None)
    q.question_type = "single_correct"
    q.stem_text = "stem"
    q.subject = "Physics"
    q.status = "pending_review"
    q.verification_status = "unverified"
    q.source_page_image_url = "source_documents/x/pages/page-0001.png"
    q.created_at = q.updated_at = datetime(2026, 9, 4, tzinfo=timezone.utc)
    return q


@patch("app.admin.router.storage.presigned_url", return_value="https://signed/x.png")
def test_detail_response_does_not_500_on_a_partial_answer_key_block(_mock_url):
    """Regression: the explanation backfill / pdf_ingest path writes only
    {"explanation": ...} into extra["answer_key"] (the key the Student
    read path expects), but _question_detail_response built
    AnswerKeyNotes(**answer_key) and crashed on the 3 vision-only fields
    it now lacks — 500-ing the admin editor for every backfilled row."""
    q = _detail_question({"answer_key": {"explanation": "why option 2"}, "pdf_ingest": {"needs_review": True}})
    resp = _question_detail_response(q)
    assert resp.answer_key_notes is not None
    assert resp.answer_key_notes.explanation == "why option 2"
    assert resp.answer_key_notes.correct_option_order_index == 0


@patch("app.admin.router.storage.presigned_url", side_effect=lambda k, *a, **kw: f"signed::{k}")
def test_detail_response_exposes_solution_image_url_for_pdf_ingest(_mock_url):
    with_key = _detail_question(
        {"pdf_ingest": {"solution_page_image_key": "source_documents/s/pages/page-0007.png"}}
    )
    assert _question_detail_response(with_key).solution_image_url == (
        "signed::source_documents/s/pages/page-0007.png"
    )

    without_key = _detail_question({"pdf_ingest": {"needs_review": True}})
    assert _question_detail_response(without_key).solution_image_url is None


@patch("app.admin.router.storage.presigned_url", return_value="https://signed/x.png")
def test_detail_response_still_reads_a_full_vision_answer_key_block(_mock_url):
    q = _detail_question(
        {"answer_key": {"correct_option_order_index": 3, "is_ambiguous": True, "explanation": "e", "reasoning": "r"}}
    )
    resp = _question_detail_response(q)
    assert resp.answer_key_notes.correct_option_order_index == 3
    assert resp.answer_key_notes.is_ambiguous is True
    assert resp.answer_key_notes.reasoning == "r"


@patch("app.admin.router.storage.presigned_url", return_value="x")
def test_saving_a_pdf_ingest_question_marks_it_manually_verified(_u):
    """No AI verification job for pdf_ingest questions — an Admin's Save in
    the review editor IS the human verification step. It must satisfy
    approve's verification gate and stay distinguishable from AI-verified."""
    q = _detail_question({"pdf_ingest": {"needs_review": True}, "answer_key": {"explanation": "why"}})
    q.status = "pending_review"
    q.verification_status = "unverified"
    admin = MagicMock(id=uuid.uuid4())
    db = MagicMock()
    db.get.return_value = q

    update_question(question_id=q.id, body=QuestionUpdate(stem_text="fixed stem"), admin=admin, db=db)

    assert q.verification_status == "verified"
    assert q.verification_version == "manual-v1"
    assert q.verified_at is not None
    assert q.extra["verification"]["method"] == "manual_admin_review"
    assert q.extra["verification"]["verified_by"] == str(admin.id)
    assert db.commit.called


@patch("app.admin.router.storage.presigned_url", return_value="x")
def test_saving_an_old_pipeline_question_does_not_touch_verification(_u):
    q = _detail_question({"classification": {"model": "m"}, "answer_key": {"explanation": "e", "reasoning": "r",
                                                                          "correct_option_order_index": 1, "is_ambiguous": False}})
    q.status = "pending_review"
    q.verification_status = "unverified"
    db = MagicMock()
    db.get.return_value = q

    update_question(question_id=q.id, body=QuestionUpdate(stem_text="x"), admin=MagicMock(id=uuid.uuid4()), db=db)

    assert q.verification_status == "unverified"
    assert "verification" not in q.extra


@patch("app.admin.router.storage.presigned_url", return_value="x")
def test_saving_an_already_approved_pdf_ingest_question_does_not_re_verify(_u):
    q = _detail_question({"pdf_ingest": {}, "answer_key": {"explanation": "e"}})
    q.status = "approved"
    q.verification_status = "verified"
    q.extra = {"pdf_ingest": {}, "answer_key": {"explanation": "e"}, "verification": {"method": "manual_admin_review"}}
    db = MagicMock()
    db.get.return_value = q
    before_verified_at = q.verified_at
    update_question(question_id=q.id, body=QuestionUpdate(stem_text="y"), admin=MagicMock(id=uuid.uuid4()), db=db)
    # status guard means the block is skipped for a non-pending question
    assert q.verified_at == before_verified_at
