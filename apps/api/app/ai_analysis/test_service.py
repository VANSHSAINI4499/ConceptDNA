"""Coverage for the AI Analysis engine (ADMIN_PANEL_BUILD.md Phase 10) —
the one real, admin-triggered Gemini call this phase adds. Same
MagicMock/SimpleNamespace, no-real-DB, no-real-Gemini-call style as
app/ai_pipeline/test_*.py (mocks generate_with_fallback, never calls it).
"""

import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.ai_analysis.schemas import AiAnalysisResult
from app.ai_analysis.service import StudentNotFoundError, generate_analysis


def _student(**overrides):
    defaults = dict(id=uuid.uuid4(), full_name="Ananya R.", standard="12th", role="student")
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def _fake_analytics():
    return SimpleNamespace(model_dump=lambda: {"overall": {"tests_completed": 3}})


def test_generate_analysis_raises_for_unknown_student():
    db = MagicMock()
    db.query.return_value.filter.return_value.one_or_none.return_value = None

    with pytest.raises(StudentNotFoundError):
        generate_analysis(db, uuid.uuid4(), uuid.uuid4(), None)


def test_generate_analysis_success_records_completed_row_with_cost():
    student = _student()
    db = MagicMock()
    db.query.return_value.filter.return_value.one_or_none.return_value = student

    parsed = AiAnalysisResult(
        summary="Doing well overall.", strengths=["Physics"], weaknesses=["Chemistry"],
        recommended_actions=["Practice more Chemistry numericals."],
    )
    fake_response = SimpleNamespace(
        parsed=parsed, text='{"summary": "..."}',
        usage_metadata=SimpleNamespace(prompt_token_count=500, candidates_token_count=100, thoughts_token_count=0),
    )

    with (
        patch("app.ai_analysis.service.compute_student_analytics", return_value=_fake_analytics()),
        patch("app.ai_analysis.service.generate_with_fallback", return_value=(fake_response, "gemini-2.5-flash")),
        patch("app.ai_analysis.service.estimate_cost_usd", return_value=0.0012),
    ):
        row = generate_analysis(db, uuid.uuid4(), student.id, None)

    assert row.status == "completed"
    assert row.summary == "Doing well overall."
    assert row.strengths == ["Physics"]
    assert row.model_used == "gemini-2.5-flash"
    assert row.input_tokens == 500
    assert row.output_tokens == 100
    assert row.estimated_cost_usd == 0.0012
    db.add.assert_called_once()
    db.commit.assert_called_once()


def test_generate_analysis_records_failed_row_when_gemini_raises():
    student = _student()
    db = MagicMock()
    db.query.return_value.filter.return_value.one_or_none.return_value = student

    with (
        patch("app.ai_analysis.service.compute_student_analytics", return_value=_fake_analytics()),
        patch("app.ai_analysis.service.generate_with_fallback", side_effect=RuntimeError("quota exhausted")),
    ):
        row = generate_analysis(db, uuid.uuid4(), student.id, None)

    assert row.status == "failed"
    assert "quota exhausted" in row.error_message
    assert row.summary is None
    db.commit.assert_called_once()


def test_generate_analysis_records_failed_row_when_model_returns_no_parsed_content():
    student = _student()
    db = MagicMock()
    db.query.return_value.filter.return_value.one_or_none.return_value = student
    fake_response = SimpleNamespace(parsed=None, text="not json", usage_metadata=None)

    with (
        patch("app.ai_analysis.service.compute_student_analytics", return_value=_fake_analytics()),
        patch("app.ai_analysis.service.generate_with_fallback", return_value=(fake_response, "gemini-2.5-flash")),
    ):
        row = generate_analysis(db, uuid.uuid4(), student.id, None)

    assert row.status == "failed"
    assert row.error_message == "Model returned no parsed content."


def test_generate_analysis_includes_attempt_context_when_test_id_given():
    student = _student()
    attempt = SimpleNamespace(status="submitted", score=88.0, submitted_at="2026-09-01")
    db = MagicMock()

    def query_side_effect(model):
        m = MagicMock()
        if model.__name__ == "Profile":
            m.filter.return_value.one_or_none.return_value = student
        else:  # Attempt
            m.filter.return_value.order_by.return_value.first.return_value = attempt
        return m

    db.query.side_effect = query_side_effect
    parsed = AiAnalysisResult(summary="s", strengths=["a"], weaknesses=["b"], recommended_actions=["c"])
    fake_response = SimpleNamespace(parsed=parsed, text="{}", usage_metadata=None)

    with (
        patch("app.ai_analysis.service.compute_student_analytics", return_value=_fake_analytics()),
        patch("app.ai_analysis.service.generate_with_fallback", return_value=(fake_response, "gemini-2.5-flash")) as mock_gen,
    ):
        row = generate_analysis(db, uuid.uuid4(), student.id, uuid.uuid4())

    assert row.status == "completed"
    prompt_sent = mock_gen.call_args[0][1][0]
    assert "Score: 88.0" in prompt_sent
