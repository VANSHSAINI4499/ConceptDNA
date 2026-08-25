"""Unit coverage for the attempt-submission flow (audited 2026-08-13 after a
reported "stuck in Processing" bug that didn't reproduce live — see
docs/exam-submission-qa-report.md). Same MagicMock/SimpleNamespace,
no-real-DB style as test_student_security.py.

Focus: the one real defect the audit found and fixed — finalize_attempt's
state transition wasn't atomic, so two near-simultaneous submit requests
(double-click, retry-after-timeout) could both pass the "is this attempt
still in_progress" check and both commit. These tests pin down the fixed,
race-safe behavior: exactly one request performs the write; a request that
loses the race still returns the identical, correctly-computed result
instead of erroring or double-writing.
"""

import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from app.auth.models import Profile
from app.tests.router import submit_test_attempt
from app.tests.service import finalize_attempt


def _make_answer(question_id, selected_option_id, is_correct, time_spent_seconds=None):
    return SimpleNamespace(
        question_id=question_id,
        selected_option_id=selected_option_id,
        is_correct=is_correct,
        time_spent_seconds=time_spent_seconds,
    )


def _make_attempt_and_test(*, answers, question_ids, marking_scheme=None):
    marking_scheme = marking_scheme or {"correct": 4, "wrong": -1, "unattempted": 0}
    test = SimpleNamespace(
        id=uuid.uuid4(),
        config={"marking_scheme": marking_scheme},
        questions=[SimpleNamespace(question_id=qid, order_index=i) for i, qid in enumerate(question_ids)],
        status="in_progress",
        submitted_at=None,
    )
    attempt = SimpleNamespace(
        id=uuid.uuid4(), test=test, answers=answers, status="in_progress",
        started_at=datetime(2026, 8, 13, 11, 0, 0, tzinfo=timezone.utc),
    )
    return attempt, test


def _db_with_no_question_rows() -> MagicMock:
    """finalize_attempt now also builds a performance report (Phase 8),
    which batch-fetches Question rows for subject/difficulty. These tests
    only assert on finalize_attempt's own score/status return value, not
    report content, so an empty question set is enough — see
    app/tests/test_performance_report.py for report-content coverage."""
    db = MagicMock()
    db.query.return_value.filter.return_value.all.return_value = []
    return db


def test_finalize_attempt_computes_score_and_marks_submitted():
    q1, q2, q3 = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    answers = [
        _make_answer(q1, uuid.uuid4(), True),
        _make_answer(q2, uuid.uuid4(), False),
        # q3 left unattempted
    ]
    attempt, test = _make_attempt_and_test(answers=answers, question_ids=[q1, q2, q3])

    db = _db_with_no_question_rows()
    db.execute.return_value = MagicMock(rowcount=1)  # this request wins the atomic UPDATE

    result = finalize_attempt(db, attempt)

    assert result == {
        "attempt_id": str(attempt.id),
        "score": 3.0,  # +4 correct, -1 wrong, 0 unattempted
        "max_possible_score": 12.0,
        "total_questions": 3,
        "correct_count": 1,
        "wrong_count": 1,
        "unattempted_count": 1,
    }
    assert test.status == "submitted"
    assert test.submitted_at is not None
    db.commit.assert_called_once()


def test_finalize_attempt_lost_race_returns_identical_result_without_double_writing():
    """Simulates the loser of a concurrent double-submit: the conditional
    UPDATE affects 0 rows because another request already won and
    committed first. The loser must still return the correct, deterministic
    result and must NOT touch test.status/test.submitted_at a second time
    (proven here by asserting the winner's own submitted_at is untouched)."""
    q1, q2 = uuid.uuid4(), uuid.uuid4()
    answers = [_make_answer(q1, uuid.uuid4(), True)]
    attempt, test = _make_attempt_and_test(answers=answers, question_ids=[q1, q2])
    winner_submitted_at = datetime(2026, 8, 13, 12, 0, 0, tzinfo=timezone.utc)
    test.status = "submitted"  # the winning request already flipped this
    test.submitted_at = winner_submitted_at

    db = _db_with_no_question_rows()
    db.execute.return_value = MagicMock(rowcount=0)  # this request lost the race

    result = finalize_attempt(db, attempt)

    assert result["correct_count"] == 1
    assert result["unattempted_count"] == 1
    assert result["score"] == 4.0
    assert test.submitted_at is winner_submitted_at  # not overwritten by the loser
    db.commit.assert_called_once()


def test_submit_test_attempt_rejects_already_submitted_attempt():
    student = MagicMock(spec=Profile)
    student.id = uuid.uuid4()
    attempt = SimpleNamespace(id=uuid.uuid4(), student_id=student.id, status="submitted")

    db = MagicMock()
    db.get.return_value = attempt

    with pytest.raises(HTTPException) as exc_info:
        submit_test_attempt(attempt_id=attempt.id, student=student, db=db)

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail["code"] == "attempt_not_in_progress"


def test_submit_test_attempt_404s_on_unknown_attempt():
    student = MagicMock(spec=Profile)
    student.id = uuid.uuid4()

    db = MagicMock()
    db.get.return_value = None

    with pytest.raises(HTTPException) as exc_info:
        submit_test_attempt(attempt_id=uuid.uuid4(), student=student, db=db)

    assert exc_info.value.status_code == 404


def test_submit_test_attempt_403s_on_another_students_attempt():
    student_a = MagicMock(spec=Profile)
    student_a.id = uuid.uuid4()
    student_b = MagicMock(spec=Profile)
    student_b.id = uuid.uuid4()

    attempt = SimpleNamespace(id=uuid.uuid4(), student_id=student_a.id, status="in_progress")
    db = MagicMock()
    db.get.return_value = attempt

    with pytest.raises(HTTPException) as exc_info:
        submit_test_attempt(attempt_id=attempt.id, student=student_b, db=db)

    assert exc_info.value.status_code == 403
