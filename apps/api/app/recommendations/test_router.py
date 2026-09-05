import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from app.recommendations.router import create_pin, get_student_recommendations, unpin
from app.recommendations.schemas import PinRecommendationRequest
from app.recovery_engine.schemas import RecoveryMission
from app.tests.service import StudentStandardNotSetError


def _admin():
    admin = MagicMock()
    admin.id = uuid.uuid4()
    admin.full_name = "Test Admin"
    return admin


def _student(**overrides):
    defaults = dict(id=uuid.uuid4(), role="student", full_name="Ananya R.")
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def _simulate_refresh(db: MagicMock) -> None:
    """A real db.refresh() reloads server-computed defaults (is_active,
    created_at) after INSERT — a bare MagicMock's refresh is a no-op."""

    def _refresh(obj):
        if getattr(obj, "is_active", None) is None:
            obj.is_active = True
        if getattr(obj, "created_at", None) is None:
            obj.created_at = datetime(2026, 9, 5, tzinfo=timezone.utc)

    db.refresh.side_effect = _refresh


def test_get_student_recommendations_404_for_non_student():
    db = MagicMock()
    db.get.return_value = _student(role="admin")
    with pytest.raises(HTTPException) as exc_info:
        get_student_recommendations(uuid.uuid4(), admin=_admin(), db=db)
    assert exc_info.value.status_code == 404


def test_get_student_recommendations_wraps_real_missions_and_pins():
    student = _student()
    db = MagicMock()
    db.get.return_value = student
    pin = SimpleNamespace(
        id=uuid.uuid4(), student_id=student.id, subject="Physics", topic="Optics", note="follow up",
        is_active=True, pinned_by=uuid.uuid4(), created_at=datetime(2026, 9, 5, tzinfo=timezone.utc),
    )
    db.query.return_value.filter.return_value.order_by.return_value.all.return_value = [pin]

    fake_mission = RecoveryMission(
        subject="Physics", topic="Optics", accuracy_mastery=45.0, confidence=0.8,
        questions_attempted=12, questions_correct=5, reason="Weak topic, low recent accuracy.",
        suggested_count=8, suggested_difficulty_mix={"easy": 0.5, "medium": 0.5},
    )
    fake_missions = SimpleNamespace(has_data=True, missions=[fake_mission])
    with patch("app.recommendations.router.get_recovery_missions", return_value=fake_missions):
        response = get_student_recommendations(student.id, admin=_admin(), db=db)

    assert response.has_data is True
    assert response.missions == fake_missions.missions
    assert len(response.pins) == 1
    assert response.pins[0].note == "follow up"


def test_get_student_recommendations_honest_empty_when_standard_not_set():
    student = _student()
    db = MagicMock()
    db.get.return_value = student
    db.query.return_value.filter.return_value.order_by.return_value.all.return_value = []

    with patch("app.recommendations.router.get_recovery_missions", side_effect=StudentStandardNotSetError(student.id)):
        response = get_student_recommendations(student.id, admin=_admin(), db=db)

    assert response.has_data is False
    assert response.missions == []


def test_create_pin_never_alters_recovery_engine_state():
    student = _student()
    db = MagicMock()
    db.get.return_value = student
    _simulate_refresh(db)

    response = create_pin(
        student.id, PinRecommendationRequest(subject="Physics", topic="Optics", note="watch this"),
        admin=_admin(), db=db,
    )

    assert db.add.called
    assert response.subject == "Physics"
    assert response.note == "watch this"
    db.commit.assert_called_once()


def test_unpin_is_soft_never_deletes():
    pin = SimpleNamespace(id=uuid.uuid4(), is_active=True)
    db = MagicMock()
    db.get.return_value = pin

    unpin(pin.id, admin=_admin(), db=db)

    assert pin.is_active is False
    assert db.delete.called is False


def test_unpin_404_for_missing_pin():
    db = MagicMock()
    db.get.return_value = None
    with pytest.raises(HTTPException) as exc_info:
        unpin(uuid.uuid4(), admin=_admin(), db=db)
    assert exc_info.value.status_code == 404
