"""Coverage for admin-authored test templates (ADMIN_PANEL_BUILD.md
Phase 7). Same MagicMock/no-real-DB style as app/students/test_students.py.
"""

import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from app.test_templates.router import (
    archive_test_template,
    assign_test_template,
    create_test_template,
    force_submit_attempt,
    publish_test_template,
    set_test_template_questions,
    update_test_template,
)
from app.test_templates.schemas import (
    AssignTemplateRequest,
    SetTemplateQuestionsRequest,
    TestTemplateConfig,
    TestTemplateCreate,
    TestTemplateUpdate,
)


def _admin():
    admin = MagicMock()
    admin.id = uuid.uuid4()
    return admin


def _simulate_refresh(db: MagicMock) -> None:
    """A real db.refresh() reloads server-computed defaults (status,
    created_at, updated_at) after INSERT — a bare MagicMock never actually
    inserts, so those stay None in-memory. Same reasoning as
    app/content/test_content.py's helper of the same name."""

    def _refresh(obj):
        now = datetime(2026, 9, 5, tzinfo=timezone.utc)
        if getattr(obj, "status", None) is None:
            obj.status = "draft"
        for attr in ("created_at", "updated_at"):
            if getattr(obj, attr, None) is None:
                setattr(obj, attr, now)

    db.refresh.side_effect = _refresh


def _template(**overrides):
    defaults = dict(
        id=uuid.uuid4(), name="NEET Mock #1", test_type="mock", standard="12th",
        config={"question_count": 4, "marking_scheme": {"correct": 4, "wrong": -1, "unattempted": 0}, "duration_minutes": 60},
        status="draft", available_from=None, available_until=None, created_by=uuid.uuid4(),
        created_at=datetime(2026, 9, 5, tzinfo=timezone.utc), updated_at=datetime(2026, 9, 5, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def test_create_test_template_adds_and_commits():
    db = MagicMock()
    _simulate_refresh(db)
    response = create_test_template(
        TestTemplateCreate(
            name="NEET Mock #1", test_type="mock", standard="12th",
            config=TestTemplateConfig(question_count=180, duration_minutes=200),
        ),
        admin=_admin(), db=db,
    )
    assert db.add.called
    assert response.name == "NEET Mock #1"
    assert response.question_count == 0


def test_update_test_template_rejects_editing_published_template():
    db = MagicMock()
    template = _template(status="published")
    db.get.return_value = template
    with pytest.raises(HTTPException) as exc_info:
        update_test_template(template.id, TestTemplateUpdate(name="New name"), admin=_admin(), db=db)
    assert exc_info.value.status_code == 400


def test_set_questions_rejects_unapproved_question():
    db = MagicMock()
    template = _template()
    db.get.return_value = template
    unapproved = SimpleNamespace(id=uuid.uuid4(), status="pending_review", is_retired=False)
    db.query.return_value.filter.return_value.all.return_value = [unapproved]
    with pytest.raises(HTTPException) as exc_info:
        set_test_template_questions(
            template.id, SetTemplateQuestionsRequest(question_ids=[str(unapproved.id)]), admin=_admin(), db=db
        )
    assert exc_info.value.status_code == 422
    assert exc_info.value.detail["code"] == "not_eligible"


def test_set_questions_rejects_retired_question():
    db = MagicMock()
    template = _template()
    db.get.return_value = template
    retired = SimpleNamespace(id=uuid.uuid4(), status="approved", is_retired=True)
    db.query.return_value.filter.return_value.all.return_value = [retired]
    with pytest.raises(HTTPException) as exc_info:
        set_test_template_questions(
            template.id, SetTemplateQuestionsRequest(question_ids=[str(retired.id)]), admin=_admin(), db=db
        )
    assert exc_info.value.status_code == 422


def test_set_questions_rejects_standard_mismatch():
    db = MagicMock()
    template = _template(standard="12th")
    db.get.return_value = template
    wrong_standard = SimpleNamespace(id=uuid.uuid4(), status="approved", is_retired=False, standard="11th")
    db.query.return_value.filter.return_value.all.return_value = [wrong_standard]
    with pytest.raises(HTTPException) as exc_info:
        set_test_template_questions(
            template.id, SetTemplateQuestionsRequest(question_ids=[str(wrong_standard.id)]), admin=_admin(), db=db
        )
    assert exc_info.value.detail["code"] == "standard_mismatch"


def test_set_questions_replaces_set_transactionally():
    db = MagicMock()
    template = _template()
    db.get.return_value = template
    q1, q2 = SimpleNamespace(id=uuid.uuid4(), status="approved", is_retired=False, standard="12th"), SimpleNamespace(
        id=uuid.uuid4(), status="approved", is_retired=False, standard="12th"
    )
    db.query.return_value.filter.return_value.all.return_value = [q1, q2]

    set_test_template_questions(
        template.id, SetTemplateQuestionsRequest(question_ids=[str(q1.id), str(q2.id)]), admin=_admin(), db=db
    )

    assert db.query.return_value.filter.return_value.delete.called
    assert db.commit.called


def test_publish_rejects_template_with_no_questions():
    db = MagicMock()
    template = _template()
    db.get.return_value = template
    db.query.return_value.filter.return_value.count.return_value = 0
    with pytest.raises(HTTPException) as exc_info:
        publish_test_template(template.id, admin=_admin(), db=db)
    assert exc_info.value.detail["code"] == "no_questions"


def test_publish_rejects_below_configured_question_count():
    db = MagicMock()
    template = _template(config={"question_count": 10})
    db.get.return_value = template
    db.query.return_value.filter.return_value.count.return_value = 3
    with pytest.raises(HTTPException) as exc_info:
        publish_test_template(template.id, admin=_admin(), db=db)
    assert exc_info.value.detail["code"] == "insufficient_questions"


def test_publish_succeeds_and_flips_status():
    db = MagicMock()
    template = _template()
    db.get.return_value = template
    db.query.return_value.filter.return_value.count.return_value = 4
    publish_test_template(template.id, admin=_admin(), db=db)
    assert template.status == "published"


def test_archive_never_deletes_row():
    db = MagicMock()
    template = _template(status="published")
    db.get.return_value = template
    db.query.return_value.filter.return_value.count.return_value = 4
    archive_test_template(template.id, admin=_admin(), db=db)
    assert template.status == "archived"
    assert db.delete.called is False


def test_assign_rejects_unpublished_template():
    db = MagicMock()
    template = _template(status="draft")
    db.get.return_value = template
    with pytest.raises(HTTPException) as exc_info:
        assign_test_template(template.id, AssignTemplateRequest(student_ids=[str(uuid.uuid4())]), admin=_admin(), db=db)
    assert exc_info.value.detail["code"] == "not_published"


def test_assign_requires_a_target():
    db = MagicMock()
    template = _template(status="published")
    db.get.return_value = template
    with pytest.raises(HTTPException) as exc_info:
        assign_test_template(template.id, AssignTemplateRequest(), admin=_admin(), db=db)
    assert exc_info.value.detail["code"] == "missing_target"


def test_assign_skips_already_assigned_students():
    db = MagicMock()
    template = _template(status="published")
    db.get.return_value = template
    student_id = uuid.uuid4()
    # This student already has a Test row for this template.
    db.query.return_value.filter.return_value.all.return_value = [(student_id,)]
    db.query.return_value.filter.return_value.order_by.return_value.all.return_value = []

    response = assign_test_template(
        template.id, AssignTemplateRequest(student_ids=[str(student_id)]), admin=_admin(), db=db
    )

    assert response.assigned_count == 0
    assert response.already_assigned_count == 1


def test_assign_skips_students_with_a_different_standard():
    db = MagicMock()
    template = _template(status="published", standard="12th")
    db.get.return_value = template
    student_id = uuid.uuid4()
    wrong_standard_student = SimpleNamespace(id=student_id, standard="11th")
    # Nobody already assigned; the one target student is the wrong standard.
    db.query.return_value.filter.return_value.all.side_effect = [[], [wrong_standard_student], []]

    response = assign_test_template(
        template.id, AssignTemplateRequest(student_ids=[str(student_id)]), admin=_admin(), db=db
    )

    assert response.assigned_count == 0
    assert response.skipped_wrong_standard_count == 1


def test_force_submit_rejects_already_submitted_attempt():
    db = MagicMock()
    attempt = SimpleNamespace(id=uuid.uuid4(), status="submitted")
    db.get.return_value = attempt
    with pytest.raises(HTTPException) as exc_info:
        force_submit_attempt(attempt.id, admin=_admin(), db=db)
    assert exc_info.value.detail["code"] == "invalid_status"


def test_force_submit_calls_finalize_attempt_and_logs():
    db = MagicMock()
    attempt = SimpleNamespace(id=uuid.uuid4(), status="in_progress")
    db.get.return_value = attempt
    with patch("app.test_templates.router.finalize_attempt", return_value={"score": 42.0}) as mock_finalize:
        response = force_submit_attempt(attempt.id, admin=_admin(), db=db)
    mock_finalize.assert_called_once_with(db, attempt)
    assert response == {"status": "submitted", "score": 42.0}


def test_force_submit_404_for_missing_attempt():
    db = MagicMock()
    db.get.return_value = None
    with pytest.raises(HTTPException) as exc_info:
        force_submit_attempt(uuid.uuid4(), admin=_admin(), db=db)
    assert exc_info.value.status_code == 404
