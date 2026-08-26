"""Coverage for bookmark persistence/retrieval (Phase 2, phases_of_question.md):
a real, server-persisted toggle — never React state, localStorage, or
frontend-only memory. Same MagicMock/SimpleNamespace, no-real-DB style as
app/tests/test_student_security.py.
"""

import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from app.bookmarks.router import list_bookmarks, toggle_bookmark_endpoint
from app.bookmarks.schemas import BookmarkToggleRequest
from app.bookmarks.service import toggle_bookmark


def _student(student_id=None):
    student = MagicMock()
    student.id = student_id or uuid.uuid4()
    return student


def _approved_question(question_id=None):
    return SimpleNamespace(
        id=question_id or uuid.uuid4(),
        status="approved",
        subject="Physics",
        chapter="Kinematics",
        topic="Projectile Motion",
        difficulty="medium",
        question_type="single_correct",
        stem_text="A ball is thrown...",
    )


def test_toggle_bookmark_creates_then_removes_on_second_call():
    db = MagicMock()
    student_id = uuid.uuid4()
    question_id = uuid.uuid4()

    # First call: no existing bookmark -> creates.
    db.query.return_value.filter_by.return_value.one_or_none.return_value = None
    created = toggle_bookmark(db, student_id, question_id, source_test_id=None)
    assert created is True
    assert db.add.called
    assert db.delete.called is False

    # Second call: an existing bookmark is now found -> removes, doesn't
    # duplicate-insert.
    db.reset_mock()
    existing = SimpleNamespace(id=uuid.uuid4(), student_id=student_id, question_id=question_id)
    db.query.return_value.filter_by.return_value.one_or_none.return_value = existing
    removed = toggle_bookmark(db, student_id, question_id, source_test_id=None)
    assert removed is False
    db.delete.assert_called_once_with(existing)
    assert db.add.called is False


def test_toggle_bookmark_drops_source_test_id_not_owned_by_student():
    """A source_test_id that belongs to a different student (or doesn't
    exist) is silently dropped rather than attached or rejected — see
    service.py's _validated_source_test_id docstring."""
    db = MagicMock()
    student_id = uuid.uuid4()
    other_students_test = SimpleNamespace(id=uuid.uuid4(), student_id=uuid.uuid4())

    db.query.return_value.filter_by.return_value.one_or_none.return_value = None
    db.get.return_value = other_students_test

    toggle_bookmark(db, student_id, uuid.uuid4(), source_test_id=other_students_test.id)

    added_bookmark = db.add.call_args[0][0]
    assert added_bookmark.source_test_id is None


def test_toggle_bookmark_endpoint_rejects_unapproved_question():
    db = MagicMock()
    db.get.return_value = SimpleNamespace(id=uuid.uuid4(), status="pending_review")

    with pytest.raises(HTTPException) as exc_info:
        toggle_bookmark_endpoint(
            BookmarkToggleRequest(question_id=str(uuid.uuid4())), student=_student(), db=db
        )
    assert exc_info.value.status_code == 404


def test_toggle_bookmark_endpoint_rejects_nonexistent_question():
    db = MagicMock()
    db.get.return_value = None

    with pytest.raises(HTTPException) as exc_info:
        toggle_bookmark_endpoint(
            BookmarkToggleRequest(question_id=str(uuid.uuid4())), student=_student(), db=db
        )
    assert exc_info.value.status_code == 404


def test_list_bookmarks_returns_only_the_authenticated_students_own_rows():
    student_a = _student()
    q1 = _approved_question()
    bookmark = SimpleNamespace(
        id=uuid.uuid4(),
        question_id=q1.id,
        source_test_id=None,
        created_at=datetime(2026, 8, 27, 9, 0, 0, tzinfo=timezone.utc),
    )

    db = MagicMock()
    db.query.return_value.join.return_value.filter.return_value.order_by.return_value.all.return_value = [
        (bookmark, q1)
    ]

    response = list_bookmarks(student=student_a, db=db)

    assert response.total == 1
    item = response.items[0]
    assert item.question_id == str(q1.id)
    assert item.subject == "Physics"
    assert item.chapter == "Kinematics"
    assert item.difficulty == "medium"

    # The query itself is what enforces the student_id filter — assert it
    # was actually applied, mirroring the pattern test_student_security.py
    # already uses for the same kind of check.
    db.query.return_value.join.return_value.filter.assert_called()


def test_list_bookmarks_empty_for_a_student_with_no_bookmarks():
    db = MagicMock()
    db.query.return_value.join.return_value.filter.return_value.order_by.return_value.all.return_value = []

    response = list_bookmarks(student=_student(), db=db)

    assert response.items == []
    assert response.total == 0
