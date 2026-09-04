"""Coverage for the milestone unlock system (Phase 4, phases_of_question.md):
sequential locking computed fresh from real Test/Attempt rows, and the
one real server-side enforcement point (start_milestone_test) that keeps
a student from reaching a locked milestone directly. Same
MagicMock/SimpleNamespace, no-real-DB style as app/tests/test_student_security.py.
"""

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from app.milestones.models import MilestoneConfig
from app.milestones.router import start_milestone_test
from app.milestones.service import compute_milestone_progress
from app.tests.models import Test
from app.tests.service import generate_test


def _config(sequence_order, pass_threshold=500, question_count=180, config_id=None):
    return SimpleNamespace(
        id=config_id or uuid.uuid4(),
        sequence_order=sequence_order,
        name=f"Milestone {sequence_order}",
        pass_threshold=pass_threshold,
        question_count=question_count,
        is_active=True,
    )


def _attempt(score, submitted_at, status="submitted"):
    return SimpleNamespace(score=score, status=status, submitted_at=submitted_at)


def _milestone_test(config_id, attempts, test_id=None):
    return SimpleNamespace(
        id=test_id or uuid.uuid4(),
        config={"milestone_config_id": str(config_id)},
        attempts=attempts,
    )


def _db_for(configs, tests):
    db = MagicMock()

    def query_side_effect(model):
        m = MagicMock()
        if model is MilestoneConfig:
            m.filter_by.return_value.order_by.return_value.all.return_value = configs
        elif model is Test:
            m.options.return_value.filter.return_value.all.return_value = tests
        return m

    db.query.side_effect = query_side_effect
    return db


def test_milestone_1_available_with_no_attempts_and_rest_locked():
    configs = [_config(1), _config(2), _config(3)]
    db = _db_for(configs, tests=[])

    result = compute_milestone_progress(db, uuid.uuid4())

    statuses = {i.sequence_order: i.status for i in result.items}
    assert statuses == {1: "available", 2: "locked", 3: "locked"}
    assert result.current_sequence_order == 1


def test_low_score_leaves_next_milestone_locked_and_current_one_retriable():
    c1 = _config(1)
    now = datetime(2026, 8, 27, tzinfo=timezone.utc)
    m1_test = _milestone_test(c1.id, [_attempt(300.0, now)])  # below 500 -> not cleared

    configs = [c1, _config(2)]
    db = _db_for(configs, tests=[m1_test])

    result = compute_milestone_progress(db, uuid.uuid4())

    by_seq = {i.sequence_order: i for i in result.items}
    assert by_seq[1].status == "not_cleared"
    assert by_seq[1].best_score == 300.0
    assert by_seq[1].completed_at is None
    assert by_seq[2].status == "locked"
    assert result.current_sequence_order == 1  # still the retriable one


def test_passing_score_clears_milestone_and_unlocks_the_next():
    c1 = _config(1)
    cleared_at = datetime(2026, 8, 27, tzinfo=timezone.utc)
    # A failed attempt followed by a later passing one — best_score and
    # completed_at must reflect the real passing attempt, not just the last one.
    m1_test = _milestone_test(
        c1.id,
        [
            _attempt(420.0, cleared_at - timedelta(days=1)),
            _attempt(560.0, cleared_at),
        ],
    )
    configs = [c1, _config(2)]
    db = _db_for(configs, tests=[m1_test])

    result = compute_milestone_progress(db, uuid.uuid4())

    by_seq = {i.sequence_order: i for i in result.items}
    assert by_seq[1].status == "cleared"
    assert by_seq[1].best_score == 560.0
    assert by_seq[1].completed_at == cleared_at
    assert by_seq[1].best_attempt_test_id == str(m1_test.id)
    assert by_seq[2].status == "available"
    assert result.current_sequence_order == 2


def test_in_progress_attempts_never_count_toward_clearing():
    c1 = _config(1)
    m1_test = _milestone_test(c1.id, [_attempt(700.0, datetime.now(timezone.utc), status="in_progress")])
    db = _db_for([c1, _config(2)], tests=[m1_test])

    result = compute_milestone_progress(db, uuid.uuid4())

    by_seq = {i.sequence_order: i for i in result.items}
    assert by_seq[1].status == "available"  # the in_progress attempt doesn't count
    assert by_seq[1].attempts == 0
    assert by_seq[2].status == "locked"


def test_all_cleared_has_no_current_sequence_order():
    now = datetime.now(timezone.utc)
    c1, c2 = _config(1), _config(2)
    tests = [
        _milestone_test(c1.id, [_attempt(600.0, now)]),
        _milestone_test(c2.id, [_attempt(600.0, now)]),
    ]
    db = _db_for([c1, c2], tests=tests)

    result = compute_milestone_progress(db, uuid.uuid4())

    assert all(i.status == "cleared" for i in result.items)
    assert result.current_sequence_order is None


def test_start_milestone_rejects_a_locked_milestone(monkeypatch):
    db = MagicMock()
    monkeypatch.setattr("app.milestones.router.get_milestone_config", lambda db, seq: _config(2))
    monkeypatch.setattr("app.milestones.router.is_milestone_unlocked", lambda db, sid, seq: False)

    with pytest.raises(HTTPException) as exc_info:
        start_milestone_test(sequence_order=2, student=MagicMock(id=uuid.uuid4()), db=db)
    assert exc_info.value.status_code == 403
    assert exc_info.value.detail["code"] == "milestone_locked"


def test_start_milestone_404s_for_a_nonexistent_milestone(monkeypatch):
    db = MagicMock()
    monkeypatch.setattr("app.milestones.router.get_milestone_config", lambda db, seq: None)

    with pytest.raises(HTTPException) as exc_info:
        start_milestone_test(sequence_order=99, student=MagicMock(id=uuid.uuid4()), db=db)
    assert exc_info.value.status_code == 404


def test_generate_test_rejects_milestone_type_directly():
    """The generic POST /tests path must never be a second, unchecked way
    to reach a milestone's questions — only app/milestones/router.py's
    start_milestone_test (which checks is_milestone_unlocked first) may
    call generate_milestone_test. generate_test itself has no "milestone"
    branch at all, so this is rejected before any question selection runs."""
    with pytest.raises(ValueError, match="Unknown test_type"):
        generate_test(MagicMock(), uuid.uuid4(), "milestone", config=None)


def test_start_milestone_returns_400_when_student_standard_not_set(monkeypatch):
    """Phase 9 (QUESTION-BANK-PIPELINE-PLAN.md): a raw StudentStandardNotSetError
    escaping this router would be an unhandled 500 (Rules.md: no bare
    500s) — must be caught and turned into a clear 400."""
    from app.tests.service import StudentStandardNotSetError

    db = MagicMock()
    config = _config(1)
    monkeypatch.setattr("app.milestones.router.get_milestone_config", lambda db, seq: config)
    monkeypatch.setattr("app.milestones.router.is_milestone_unlocked", lambda db, sid, seq: True)

    def raise_not_set(db, sid, cfg):
        raise StudentStandardNotSetError(sid)

    monkeypatch.setattr("app.milestones.router.generate_milestone_test", raise_not_set)

    with pytest.raises(HTTPException) as exc_info:
        start_milestone_test(sequence_order=1, student=MagicMock(id=uuid.uuid4()), db=db)
    assert exc_info.value.status_code == 400
    assert exc_info.value.detail["code"] == "standard_not_set"


def test_start_milestone_generates_a_test_once_unlocked(monkeypatch):
    db = MagicMock()
    config = _config(1)
    created_test = SimpleNamespace(id=uuid.uuid4())

    monkeypatch.setattr("app.milestones.router.get_milestone_config", lambda db, seq: config)
    monkeypatch.setattr("app.milestones.router.is_milestone_unlocked", lambda db, sid, seq: True)
    monkeypatch.setattr("app.milestones.router.generate_milestone_test", lambda db, sid, cfg: created_test)

    response = start_milestone_test(sequence_order=1, student=MagicMock(id=uuid.uuid4()), db=db)

    assert response.test_id == str(created_test.id)
