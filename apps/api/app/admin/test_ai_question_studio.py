"""Coverage for AI Question Studio (ADMIN_PANEL_BUILD.md Phase 5). Same
MagicMock/no-real-DB style as app/content/test_content.py, plus mocking the
Gemini call itself (never hits the real API in tests).
"""

import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from app.admin.router import (
    generate_ai_question_draft,
    save_ai_question_draft,
    submit_question_for_review,
    update_question,
)
from app.admin.schemas import (
    GenerateQuestionDraftRequest,
    GeneratedOptionPreview,
    QuestionUpdate,
    SaveQuestionDraftRequest,
)


def _admin():
    admin = MagicMock()
    admin.id = uuid.uuid4()
    admin.email = "admin.test@conceptdna.internal"
    return admin


def _generated_draft():
    option_cls = SimpleNamespace
    options = [
        option_cls(content="Option A", is_correct=True),
        option_cls(content="Option B", is_correct=False),
        option_cls(content="Option C", is_correct=False),
        option_cls(content="Option D", is_correct=False),
    ]
    return SimpleNamespace(stem_text="A ball is thrown...", options=options, explanation="Because...", difficulty="medium")


def test_generate_rejects_invalid_standard():
    with pytest.raises(HTTPException) as exc_info:
        generate_ai_question_draft(
            GenerateQuestionDraftRequest(standard="9th", subject="Physics", chapter="Kinematics", difficulty="medium"),
            admin=_admin(),
        )
    assert exc_info.value.status_code == 422


def test_generate_calls_gemini_and_returns_preview_without_persisting():
    with patch("app.admin.router.generate_question_draft", return_value=(_generated_draft(), "gemini-2.5-pro")) as mock_gen:
        response = generate_ai_question_draft(
            GenerateQuestionDraftRequest(standard="12th", subject="Physics", chapter="Kinematics", difficulty="medium"),
            admin=_admin(),
        )
    mock_gen.assert_called_once_with("12th", "Physics", "Kinematics", "medium", None)
    assert response.model == "gemini-2.5-pro"
    assert len(response.options) == 4
    assert sum(1 for o in response.options if o.is_correct) == 1


def _draft_request(**overrides):
    defaults = dict(
        standard="12th", subject="Physics", chapter="Kinematics", difficulty="medium", topic=None,
        stem_text="A ball is thrown...",
        options=[
            GeneratedOptionPreview(content="A", is_correct=True),
            GeneratedOptionPreview(content="B", is_correct=False),
            GeneratedOptionPreview(content="C", is_correct=False),
            GeneratedOptionPreview(content="D", is_correct=False),
        ],
        explanation="Because...",
        generated_by_model="gemini-2.5-pro",
    )
    defaults.update(overrides)
    return SaveQuestionDraftRequest(**defaults)


def test_save_draft_rejects_more_than_one_correct_option():
    body = _draft_request(
        options=[
            GeneratedOptionPreview(content="A", is_correct=True),
            GeneratedOptionPreview(content="B", is_correct=True),
            GeneratedOptionPreview(content="C", is_correct=False),
            GeneratedOptionPreview(content="D", is_correct=False),
        ]
    )
    db = MagicMock()
    with pytest.raises(HTTPException) as exc_info:
        save_ai_question_draft(body, admin=_admin(), db=db)
    assert exc_info.value.status_code == 422
    assert db.add.called is False


def test_save_draft_persists_with_placeholder_image_and_unverified_status():
    db = MagicMock()
    # _question_detail_response needs a fully-shaped Question row (every
    # column) — irrelevant to what this test checks (what got persisted),
    # so stub it out rather than hand-building that whole fixture.
    with (
        patch("app.admin.router._ai_question_studio_placeholder_image", return_value="ai-question-studio/x/placeholder.png"),
        patch("app.admin.router._question_detail_response", return_value=None),
    ):
        save_ai_question_draft(_draft_request(), admin=_admin(), db=db)

    added_question = db.add.call_args_list[0][0][0]
    assert added_question.status == "extracted"
    assert added_question.verification_status == "unverified"
    assert added_question.source_page_image_url == "ai-question-studio/x/placeholder.png"
    assert added_question.extra["answer_key"]["explanation"] == "Because..."
    assert added_question.extra["ai_question_studio"]["generated_by_model"] == "gemini-2.5-pro"

    from app.questions.models import Option

    added_options = [c[0][0] for c in db.add.call_args_list if isinstance(c[0][0], Option)]
    assert len(added_options) == 4
    assert sum(1 for o in added_options if o.is_correct) == 1


def test_submit_for_review_transitions_extracted_to_pending_review():
    db = MagicMock()
    question = SimpleNamespace(id=uuid.uuid4(), status="extracted")
    db.get.return_value = question
    with patch("app.admin.router._question_detail_response", return_value=None):
        submit_question_for_review(question.id, admin=_admin(), db=db)
    assert question.status == "pending_review"


def test_submit_for_review_rejects_already_pending_question():
    db = MagicMock()
    question = SimpleNamespace(id=uuid.uuid4(), status="pending_review")
    db.get.return_value = question
    with pytest.raises(HTTPException) as exc_info:
        submit_question_for_review(question.id, admin=_admin(), db=db)
    assert exc_info.value.status_code == 400


def test_submit_for_review_404_for_missing_question():
    db = MagicMock()
    db.get.return_value = None
    with pytest.raises(HTTPException) as exc_info:
        submit_question_for_review(uuid.uuid4(), admin=_admin(), db=db)
    assert exc_info.value.status_code == 404


def test_editing_extracted_studio_question_marks_verified_and_flips_to_draft():
    db = MagicMock()
    question = SimpleNamespace(
        id=uuid.uuid4(), status="extracted", extra={"ai_question_studio": {}}, options=[],
        verification_status="unverified", verification_confidence=None, verification_version=None, verified_at=None,
        stem_text="old", subject="Physics", chapter="Kinematics", topic=None, difficulty="medium",
        estimated_time_seconds=None,
    )
    db.get.return_value = question
    with patch("app.admin.router._question_detail_response", return_value=None):
        update_question(question.id, QuestionUpdate(stem_text="edited stem"), admin=_admin(), db=db)

    assert question.status == "draft"
    assert question.verification_status == "verified"
    assert question.extra["verification"]["method"] == "manual_admin_review"
