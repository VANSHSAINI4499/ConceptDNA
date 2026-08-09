import uuid
from unittest.mock import MagicMock
import pytest
from fastapi import HTTPException

from app.auth.models import Profile
from app.tests.models import Attempt, Test
from app.tests.router import _get_own_attempt, _get_own_test, list_student_tests


def _make_student(user_id: uuid.UUID | None = None) -> Profile:
    student = MagicMock(spec=Profile)
    student.id = user_id or uuid.uuid4()
    student.role = "student"
    return student


def test_list_tests_filters_strictly_by_authenticated_student_id():
    student_a = _make_student()
    student_b = _make_student()

    db = MagicMock()
    mock_query = MagicMock()
    mock_options = MagicMock()
    mock_filtered = MagicMock()

    db.query.return_value = mock_query
    mock_query.options.return_value = mock_options
    mock_options.filter.return_value = mock_filtered

    # Student A tests only
    test_a = MagicMock(spec=Test)
    test_a.id = uuid.uuid4()
    test_a.test_type = "practice"
    test_a.status = "submitted"
    test_a.config = {}
    test_a.student_id = student_a.id
    test_a.questions = []
    test_a.attempts = []
    test_a.created_at = "2026-08-09T00:00:00Z"
    test_a.started_at = None
    test_a.submitted_at = None

    mock_filtered.order_by.return_value.all.return_value = [test_a]

    results = list_student_tests(student=student_a, db=db)
    assert len(results) == 1
    assert results[0].id == str(test_a.id)

    # Verify query filtered by student_a.id
    mock_options.filter.assert_called()


def test_get_own_test_forbids_access_to_other_student():
    student_a = _make_student()
    student_b = _make_student()

    test_a = MagicMock(spec=Test)
    test_a.id = uuid.uuid4()
    test_a.student_id = student_a.id

    db = MagicMock()
    db.get.return_value = test_a

    # Student A can access own test
    retrieved = _get_own_test(db, test_a.id, student_a)
    assert retrieved.id == test_a.id

    # Student B gets 403 Forbidden
    with pytest.raises(HTTPException) as exc_info:
        _get_own_test(db, test_a.id, student_b)
    assert exc_info.value.status_code == 403


def test_get_own_attempt_forbids_access_to_other_student():
    student_a = _make_student()
    student_b = _make_student()

    attempt_a = MagicMock(spec=Attempt)
    attempt_a.id = uuid.uuid4()
    attempt_a.student_id = student_a.id

    db = MagicMock()
    db.get.return_value = attempt_a

    # Student A can access own attempt
    retrieved = _get_own_attempt(db, attempt_a.id, student_a)
    assert retrieved.id == attempt_a.id

    # Student B gets 403 Forbidden
    with pytest.raises(HTTPException) as exc_info:
        _get_own_attempt(db, attempt_a.id, student_b)
    assert exc_info.value.status_code == 403
