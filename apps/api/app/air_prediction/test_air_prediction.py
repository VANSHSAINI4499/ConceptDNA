"""Coverage for Phase 6's targeted fix (phases_of_question.md): a Milestone
test is the same full-length, 180-question/720-mark format as Mock and
must be weighted the same way — not lumped into the partial-length
Diagnostic/Practice bucket. Same monkeypatch-the-collaborator style as
app/bookmarks/test_bookmarks.py's router tests.
"""

import uuid
from types import SimpleNamespace

from app.air_prediction.service import predict_air


def _progression_item(test_type, score, max_possible_score=720):
    return SimpleNamespace(test_type=test_type, score=score, max_possible_score=max_possible_score)


def _analytics(progression):
    return SimpleNamespace(progression=progression)


def test_milestone_attempts_are_treated_as_full_length_like_mock(monkeypatch):
    # No mock attempts at all — only a milestone one. Before the fix this
    # fell into the "other" (diagnostic/practice) bucket instead.
    progression = [_progression_item("milestone", 600.0)]
    monkeypatch.setattr(
        "app.air_prediction.service.compute_student_analytics",
        lambda db, sid: _analytics(progression),
    )

    result = predict_air(db=None, student_id=uuid.uuid4())

    assert result.has_data is True
    assert result.confidence_basis == "Based on 1 mock/milestone test(s)"


def test_milestone_and_mock_attempts_share_the_same_bucket(monkeypatch):
    progression = [
        _progression_item("mock", 500.0),
        _progression_item("milestone", 600.0),
        _progression_item("diagnostic", 200.0, max_possible_score=160),
    ]
    monkeypatch.setattr(
        "app.air_prediction.service.compute_student_analytics",
        lambda db, sid: _analytics(progression),
    )

    result = predict_air(db=None, student_id=uuid.uuid4())

    # 2 full-length attempts used (mock + milestone), the diagnostic excluded.
    assert result.confidence_basis == "Based on 2 mock/milestone test(s)"


def test_falls_back_to_diagnostic_practice_bucket_when_no_full_length_attempts_exist(monkeypatch):
    progression = [_progression_item("practice", 40.0, max_possible_score=60)]
    monkeypatch.setattr(
        "app.air_prediction.service.compute_student_analytics",
        lambda db, sid: _analytics(progression),
    )

    result = predict_air(db=None, student_id=uuid.uuid4())

    assert result.confidence_basis == "Based on 1 diagnostic/practice test(s)"
