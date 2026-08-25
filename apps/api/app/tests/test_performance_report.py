"""Unit coverage for Phase 8's persisted per-attempt performance report
(app/tests/service.py's _build_attempt_report). Same MagicMock/SimpleNamespace,
no-real-DB style as test_submission_flow.py.
"""

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

from app.tests.service import _build_attempt_report

MARKING_SCHEME = {"correct": 4, "wrong": -1, "unattempted": 0}


def _question(subject, difficulty):
    return SimpleNamespace(id=uuid.uuid4(), subject=subject, difficulty=difficulty)


def _tq(question_id, order_index):
    return SimpleNamespace(question_id=question_id, order_index=order_index)


def _answer(question_id, selected_option_id, is_correct, time_spent_seconds=None):
    return SimpleNamespace(
        question_id=question_id,
        selected_option_id=selected_option_id,
        is_correct=is_correct,
        time_spent_seconds=time_spent_seconds,
    )


def test_build_attempt_report_subject_and_difficulty_breakdown():
    phy_easy = _question("Physics", "easy")
    phy_hard = _question("Physics", "hard")
    chem_easy = _question("Chemistry", "easy")

    test = SimpleNamespace(questions=[_tq(phy_easy.id, 0), _tq(phy_hard.id, 1), _tq(chem_easy.id, 2)], config={})
    answers_by_question = {
        phy_easy.id: _answer(phy_easy.id, uuid.uuid4(), True, time_spent_seconds=30),
        phy_hard.id: _answer(phy_hard.id, uuid.uuid4(), False, time_spent_seconds=90),
        # chem_easy left unattempted
    }

    db = MagicMock()
    db.query.return_value.filter.return_value.all.return_value = [phy_easy, phy_hard, chem_easy]

    started_at = datetime(2026, 8, 20, 10, 0, 0, tzinfo=timezone.utc)
    submitted_at = started_at + timedelta(minutes=15)
    attempt = SimpleNamespace(started_at=started_at)

    report = _build_attempt_report(
        db, attempt, test, answers_by_question, MARKING_SCHEME,
        correct=1, wrong=1, unattempted=1, score=3.0, submitted_at=submitted_at,
    )

    assert report["total_questions"] == 3
    assert report["correct_count"] == 1
    assert report["wrong_count"] == 1
    assert report["unattempted_count"] == 1
    assert report["score"] == 3.0
    assert report["max_possible_score"] == 12
    assert report["accuracy_percentage"] == 50.0  # 1 correct of 2 attempted
    assert report["time_taken_seconds"] == 900  # 15 minutes, from started_at/submitted_at

    subjects = {s["subject"]: s for s in report["subject_breakdown"]}
    assert subjects["Physics"] == {
        "subject": "Physics", "total": 2, "correct": 1, "wrong": 1, "unattempted": 0, "accuracy_percentage": 50.0,
    }
    assert subjects["Chemistry"] == {
        "subject": "Chemistry", "total": 1, "correct": 0, "wrong": 0, "unattempted": 1, "accuracy_percentage": None,
    }

    difficulties = {d["difficulty"]: d for d in report["difficulty_breakdown"]}
    assert difficulties["easy"]["total"] == 2
    assert difficulties["hard"]["total"] == 1

    ordered_ids = [q["question_id"] for q in report["question_breakdown"]]
    assert ordered_ids == [str(phy_easy.id), str(phy_hard.id), str(chem_easy.id)]
    assert report["question_breakdown"][0]["is_correct"] is True
    assert report["question_breakdown"][0]["time_spent_seconds"] == 30
    assert report["question_breakdown"][2]["is_correct"] is None  # unattempted, per requirement's own terminology


def test_build_attempt_report_treats_null_selected_option_as_unattempted():
    q = _question("Physics", "easy")
    test = SimpleNamespace(questions=[_tq(q.id, 0)], config={})
    # selected_option_id=None (student cleared their response) — same
    # "unattempted" semantics submit_answer/finalize_attempt already use,
    # even though an AttemptAnswer row exists.
    answers_by_question = {q.id: _answer(q.id, None, None)}
    db = MagicMock()
    db.query.return_value.filter.return_value.all.return_value = [q]
    now = datetime.now(timezone.utc)
    attempt = SimpleNamespace(started_at=now)

    report = _build_attempt_report(
        db, attempt, test, answers_by_question, MARKING_SCHEME,
        correct=0, wrong=0, unattempted=1, score=0.0, submitted_at=now,
    )

    assert report["question_breakdown"][0]["is_correct"] is None
    assert report["subject_breakdown"][0]["unattempted"] == 1


def test_build_attempt_report_all_unattempted_has_zero_accuracy_not_none():
    q = _question("Physics", "easy")
    test = SimpleNamespace(questions=[_tq(q.id, 0)], config={})
    db = MagicMock()
    db.query.return_value.filter.return_value.all.return_value = [q]
    now = datetime.now(timezone.utc)
    attempt = SimpleNamespace(started_at=now)

    report = _build_attempt_report(
        db, attempt, test, {}, MARKING_SCHEME,
        correct=0, wrong=0, unattempted=1, score=0.0, submitted_at=now,
    )

    # Top-level accuracy is 0.0 (never attempted anything), distinct from a
    # per-bucket accuracy_percentage of None (that bucket specifically had
    # nothing attempted) — both are meaningful, not interchangeable.
    assert report["accuracy_percentage"] == 0.0


def test_build_attempt_report_caps_time_taken_at_test_duration():
    """finalize_attempt never rejects a late submit (a flaky network can
    retry it minutes after the real deadline). Without a cap, that inflates
    time_taken_seconds with pure submit-lag, not real time spent on the
    test — this pins the fix down."""
    q = _question("Physics", "easy")
    test = SimpleNamespace(questions=[_tq(q.id, 0)], config={"duration_seconds": 600})  # 10-minute test
    db = MagicMock()
    db.query.return_value.filter.return_value.all.return_value = [q]
    started_at = datetime(2026, 8, 20, 10, 0, 0, tzinfo=timezone.utc)
    submitted_at = started_at + timedelta(minutes=25)  # arrived 15 minutes late
    attempt = SimpleNamespace(started_at=started_at)

    report = _build_attempt_report(
        db, attempt, test, {}, MARKING_SCHEME,
        correct=0, wrong=0, unattempted=1, score=0.0, submitted_at=submitted_at,
    )

    assert report["time_taken_seconds"] == 600  # capped, not the raw 1500s


def test_build_attempt_report_uses_raw_wall_clock_for_untimed_test():
    """A test generated before Phase 7 (no duration_seconds) has nothing to
    cap against — same backward-compatible "stays untimed" behavior as
    attempt_remaining_seconds."""
    q = _question("Physics", "easy")
    test = SimpleNamespace(questions=[_tq(q.id, 0)], config={})  # no duration_seconds recorded
    db = MagicMock()
    db.query.return_value.filter.return_value.all.return_value = [q]
    started_at = datetime(2026, 8, 20, 10, 0, 0, tzinfo=timezone.utc)
    submitted_at = started_at + timedelta(minutes=25)
    attempt = SimpleNamespace(started_at=started_at)

    report = _build_attempt_report(
        db, attempt, test, {}, MARKING_SCHEME,
        correct=0, wrong=0, unattempted=1, score=0.0, submitted_at=submitted_at,
    )

    assert report["time_taken_seconds"] == 1500
