"""Coverage for Students/Batches (ADMIN_PANEL_BUILD.md Phase 4). Same
MagicMock/no-real-DB style as app/content/test_content.py.
"""

import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from app.students.router import (
    create_batch,
    deactivate_batch,
    get_student,
    reset_student_password,
    update_batch,
    update_student,
)
from app.students.schemas import BatchCreate, BatchUpdate, StudentUpdate


def _admin():
    admin = MagicMock()
    admin.id = uuid.uuid4()
    return admin


def _simulate_refresh(db: MagicMock) -> None:
    """A real db.refresh() reloads server-computed defaults from Postgres
    after INSERT — a bare MagicMock doesn't. Same reasoning as
    app/content/test_content.py's helper of the same name."""

    def _refresh(obj):
        if getattr(obj, "is_active", None) is None:
            obj.is_active = True
        now = datetime(2026, 9, 5, tzinfo=timezone.utc)
        if getattr(obj, "created_at", None) is None:
            obj.created_at = now
        if getattr(obj, "updated_at", None) is None:
            obj.updated_at = now

    db.refresh.side_effect = _refresh


def _student_profile(**overrides):
    defaults = dict(
        id=uuid.uuid4(), full_name="Ananya R.", email="ananya@example.com", role="student",
        is_active=True, standard="12th", batch_id=None, plan_status="active", plan_id=None,
        plan_expires_at=None, consent_record=None, created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        date_of_birth=None, is_minor=False, phone=None, phone_verified=False,
    )
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def test_update_student_deactivate_logs_and_commits():
    db = MagicMock()
    profile = _student_profile()
    db.get.return_value = profile
    db.query.return_value.filter.return_value.all.return_value = []

    response = update_student(profile.id, StudentUpdate(is_active=False), admin=_admin(), db=db)

    assert profile.is_active is False
    assert db.commit.called
    assert response.is_active is False


def test_update_student_404_for_non_student_profile():
    db = MagicMock()
    db.get.return_value = _student_profile(role="admin")
    with pytest.raises(HTTPException) as exc_info:
        update_student(uuid.uuid4(), StudentUpdate(is_active=False), admin=_admin(), db=db)
    assert exc_info.value.status_code == 404


def test_update_student_rejects_unknown_batch():
    db = MagicMock()
    profile = _student_profile()
    db.get.side_effect = lambda model, id_: profile if id_ == profile.id else None
    with pytest.raises(HTTPException) as exc_info:
        update_student(profile.id, StudentUpdate(batch_id=str(uuid.uuid4())), admin=_admin(), db=db)
    assert exc_info.value.status_code == 422


def test_update_student_clear_batch_sets_none():
    db = MagicMock()
    profile = _student_profile(batch_id=uuid.uuid4())
    db.get.return_value = profile
    db.query.return_value.filter.return_value.all.return_value = []

    update_student(profile.id, StudentUpdate(clear_batch=True), admin=_admin(), db=db)

    assert profile.batch_id is None


def test_get_student_computes_average_score_from_submitted_attempts_only():
    db = MagicMock()
    profile = _student_profile()
    db.query.return_value.options.return_value.filter.return_value.one_or_none.return_value = profile

    test_a = SimpleNamespace(test_type="mock")
    test_b = SimpleNamespace(test_type="practice")
    attempts = [
        SimpleNamespace(id=uuid.uuid4(), status="submitted", score=80.0, started_at=datetime(2026, 1, 3, tzinfo=timezone.utc), submitted_at=datetime(2026, 1, 3, tzinfo=timezone.utc), test=test_a),
        SimpleNamespace(id=uuid.uuid4(), status="submitted", score=60.0, started_at=datetime(2026, 1, 2, tzinfo=timezone.utc), submitted_at=datetime(2026, 1, 2, tzinfo=timezone.utc), test=test_b),
        SimpleNamespace(id=uuid.uuid4(), status="in_progress", score=None, started_at=datetime(2026, 1, 1, tzinfo=timezone.utc), submitted_at=None, test=test_a),
    ]
    db.query.return_value.filter.return_value.order_by.return_value.all.return_value = attempts

    response = get_student(profile.id, admin=_admin(), db=db)

    assert response.total_attempts == 3
    assert response.submitted_attempts == 2
    assert response.average_score == 70.0


def test_get_student_404_for_missing_or_non_student():
    db = MagicMock()
    db.query.return_value.options.return_value.filter.return_value.one_or_none.return_value = None
    with pytest.raises(HTTPException) as exc_info:
        get_student(uuid.uuid4(), admin=_admin(), db=db)
    assert exc_info.value.status_code == 404


def test_reset_student_password_generates_link_via_supabase_admin():
    db = MagicMock()
    profile = _student_profile()
    db.get.return_value = profile

    fake_result = SimpleNamespace(properties=SimpleNamespace(action_link="https://supabase.example/recover?token=abc"))
    fake_client = MagicMock()
    fake_client.auth.admin.generate_link.return_value = fake_result

    with patch("app.students.router.create_client", return_value=fake_client):
        response = reset_student_password(profile.id, admin=_admin(), db=db)

    fake_client.auth.admin.generate_link.assert_called_once_with({"type": "recovery", "email": profile.email})
    assert response.reset_link == "https://supabase.example/recover?token=abc"
    assert db.commit.called


def test_create_batch_adds_and_commits():
    db = MagicMock()
    _simulate_refresh(db)
    response = create_batch(BatchCreate(name="NEET 2026 Morning", standard="12th"), admin=_admin(), db=db)
    assert db.add.called
    assert response.name == "NEET 2026 Morning"
    assert response.student_count == 0


def test_deactivate_batch_never_deletes():
    db = MagicMock()
    batch = SimpleNamespace(id=uuid.uuid4(), is_active=True)
    db.get.return_value = batch
    deactivate_batch(batch.id, admin=_admin(), db=db)
    assert batch.is_active is False
    assert db.delete.called is False


def test_update_batch_404_for_missing_batch():
    db = MagicMock()
    db.get.return_value = None
    with pytest.raises(HTTPException) as exc_info:
        update_batch(uuid.uuid4(), BatchUpdate(name="X"), admin=_admin(), db=db)
    assert exc_info.value.status_code == 404
