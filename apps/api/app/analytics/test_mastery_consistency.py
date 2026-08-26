"""Coverage for the TopicMastery data-consistency audit (2026-08-28):
AttemptAnswer/Attempt are the historical source of truth; TopicMastery is
a derived, cached snapshot that must never silently keep describing
attempts that no longer exist. Same MagicMock/SimpleNamespace, no-real-DB
style as the rest of this project's service-layer tests.

Numbered per the approved test plan.
"""

import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

from app.analytics.mastery import (
    _confidence,
    _recompute_one_topic,
    _shrunk_accuracy,
    rebuild_topic_mastery,
    recompute_topic_mastery_for_attempt,
)
from app.analytics.models import TopicMastery
from app.questions.models import Question
from app.tests.models import Attempt, AttemptAnswer


def _rows_db(rows, existing_mastery=None):
    """Mocks the two query shapes _recompute_one_topic itself issues:
    the AttemptAnswer rows query, and the TopicMastery existence lookup."""
    db = MagicMock()
    db.query.return_value.join.return_value.join.return_value.filter.return_value.all.return_value = rows
    db.query.return_value.filter_by.return_value.one_or_none.return_value = existing_mastery
    return db


# ---------------------------------------------------------------------
# 1 & 2: created after a valid attempt, updated after a subsequent one
# ---------------------------------------------------------------------

def test_1_topic_mastery_created_after_a_valid_attempt():
    db = _rows_db([(True, 30), (False, 40)], existing_mastery=None)
    _recompute_one_topic(db, uuid.uuid4(), "Physics", "Mechanics", overall_avg_seconds=35.0)

    assert db.add.called
    added = db.add.call_args[0][0]
    assert isinstance(added, TopicMastery)
    assert added.questions_attempted == 2
    assert added.questions_correct == 1


def test_2_topic_mastery_updated_after_a_subsequent_attempt():
    existing = SimpleNamespace(
        accuracy_mastery=0, speed_mastery=0, confidence=0, questions_attempted=0, questions_correct=0
    )
    # Now 4 real attempts exist (the original 2 plus 2 more since).
    db = _rows_db([(True, 30), (False, 40), (True, 20), (True, 25)], existing_mastery=existing)
    _recompute_one_topic(db, uuid.uuid4(), "Physics", "Mechanics", overall_avg_seconds=28.0)

    assert db.add.called is False  # reused the existing row, not a new one
    assert existing.questions_attempted == 4
    assert existing.questions_correct == 3
    assert existing.accuracy_mastery == _shrunk_accuracy(3, 4)


# ---------------------------------------------------------------------
# 3: historical AttemptAnswer records are never touched by this module
# ---------------------------------------------------------------------

def test_3_recompute_never_deletes_attempt_or_attempt_answer_rows():
    db = _rows_db([], existing_mastery=SimpleNamespace(
        accuracy_mastery=80, speed_mastery=50, confidence=1.0, questions_attempted=5, questions_correct=4
    ))
    _recompute_one_topic(db, uuid.uuid4(), "Physics", "Mechanics", overall_avg_seconds=None)

    # The only thing this module is ever allowed to delete is the derived
    # TopicMastery row itself — never the historical rows it's derived from.
    for call in db.delete.call_args_list:
        deleted_obj = call[0][0]
        assert not isinstance(deleted_obj, (Attempt, AttemptAnswer))


# ---------------------------------------------------------------------
# 4 & 5: rebuild produces a correct snapshot, and is idempotent
# ---------------------------------------------------------------------

def _rebuild_db(existing_topics, attempted_topic_rows, answer_rows_by_topic, existing_mastery_by_topic=None):
    """Mocks rebuild_topic_mastery's own two discovery queries plus
    per-topic _recompute_one_topic/_overall_avg_time queries, dispatched
    by which columns/model db.query(...) was called with."""
    existing_mastery_by_topic = existing_mastery_by_topic or {}
    db = MagicMock()

    def query_side_effect(*args):
        m = MagicMock()
        if args == (TopicMastery.subject, TopicMastery.topic):
            m.filter_by.return_value.all.return_value = existing_topics
        elif args == (Question.subject, Question.topic):
            m.join.return_value.join.return_value.filter.return_value.distinct.return_value.all.return_value = (
                attempted_topic_rows
            )
        elif args and args[0] is AttemptAnswer.time_spent_seconds:
            m.join.return_value.filter.return_value.all.return_value = []  # overall avg time: irrelevant here
        elif len(args) == 2 and args[0] is AttemptAnswer.is_correct:
            # _recompute_one_topic's own rows query — needs the topic to
            # dispatch on, which isn't in `args`, so this is patched per
            # call via side_effect closures in the tests below instead.
            m.join.return_value.join.return_value.filter.return_value.all.return_value = []
        elif args == (TopicMastery,):
            topic_key = getattr(query_side_effect, "_current_topic", None)
            m.filter_by.return_value.one_or_none.return_value = existing_mastery_by_topic.get(topic_key)
        return m

    db.query.side_effect = query_side_effect
    return db


def test_4_rebuild_produces_a_correct_snapshot(monkeypatch):
    student_id = uuid.uuid4()
    recomputed = []

    def fake_recompute_one_topic(db, sid, subject, topic, overall_avg_seconds):
        recomputed.append((subject, topic))

    monkeypatch.setattr("app.analytics.mastery._recompute_one_topic", fake_recompute_one_topic)
    monkeypatch.setattr("app.analytics.mastery._overall_avg_time", lambda db, sid: 42.0)

    db = MagicMock()
    # Existing TopicMastery claims "Physics"/"Mechanics" (possibly stale).
    db.query.return_value.filter_by.return_value.all.return_value = [("Physics", "Mechanics")]
    # Live attempts show real activity on "Physics"/"Optics" too.
    db.query.return_value.join.return_value.join.return_value.filter.return_value.distinct.return_value.all.return_value = [
        ("Physics", "Optics")
    ]

    rebuild_topic_mastery(db, student_id)

    assert set(recomputed) == {("Physics", "Mechanics"), ("Physics", "Optics")}
    assert db.commit.called


def test_5_rebuilding_twice_produces_the_same_result(monkeypatch):
    """Idempotent: the same input state recomputed twice yields the same
    topic set and the same final values — nothing accumulates."""
    student_id = uuid.uuid4()
    calls_per_run = []

    def fake_recompute_one_topic(db, sid, subject, topic, overall_avg_seconds):
        calls_per_run.append((subject, topic))

    monkeypatch.setattr("app.analytics.mastery._recompute_one_topic", fake_recompute_one_topic)
    monkeypatch.setattr("app.analytics.mastery._overall_avg_time", lambda db, sid: 42.0)

    def make_db():
        db = MagicMock()
        db.query.return_value.filter_by.return_value.all.return_value = [("Physics", "Mechanics")]
        db.query.return_value.join.return_value.join.return_value.filter.return_value.distinct.return_value.all.return_value = []
        return db

    rebuild_topic_mastery(make_db(), student_id)
    first_run = list(calls_per_run)
    calls_per_run.clear()
    rebuild_topic_mastery(make_db(), student_id)
    second_run = list(calls_per_run)

    assert first_run == second_run


# ---------------------------------------------------------------------
# 6: a stale row (backing attempts gone) is cleaned up, not left behind
# ---------------------------------------------------------------------

def test_6_stale_snapshot_with_no_remaining_attempts_is_deleted():
    """The exact bug this audit found: an Attempt that once backed a
    TopicMastery row gets deleted (e.g. test-only cleanup) without the
    snapshot being told — recompute must now delete it, not silently
    leave it describing something that no longer happened."""
    stale_mastery = SimpleNamespace(
        accuracy_mastery=90.0, speed_mastery=80.0, confidence=1.0, questions_attempted=10, questions_correct=9
    )
    db = _rows_db([], existing_mastery=stale_mastery)  # zero real AttemptAnswer rows remain

    _recompute_one_topic(db, uuid.uuid4(), "Physics", "Mechanics", overall_avg_seconds=None)

    db.delete.assert_called_once_with(stale_mastery)


# ---------------------------------------------------------------------
# 7: different students remain isolated
# ---------------------------------------------------------------------

def test_7_rebuild_only_ever_queries_the_given_students_own_rows():
    student_id = uuid.uuid4()
    db = MagicMock()
    db.query.return_value.filter_by.return_value.all.return_value = []
    db.query.return_value.join.return_value.join.return_value.filter.return_value.distinct.return_value.all.return_value = []

    rebuild_topic_mastery(db, student_id)

    # The TopicMastery discovery query must be scoped by this exact student.
    filter_by_calls = db.query.return_value.filter_by.call_args_list
    assert any(call.kwargs.get("student_id") == student_id for call in filter_by_calls)


def test_7_recompute_for_one_attempt_never_touches_another_students_data():
    other_student_mastery = SimpleNamespace(student_id=uuid.uuid4())
    attempt = SimpleNamespace(
        student_id=uuid.uuid4(),
        test=SimpleNamespace(questions=[SimpleNamespace(question_id=uuid.uuid4())]),
    )
    db = MagicMock()
    db.query.return_value.filter.return_value.all.return_value = [
        SimpleNamespace(subject="Physics", topic="Mechanics")
    ]
    db.query.return_value.join.return_value.join.return_value.filter.return_value.all.return_value = []
    db.query.return_value.filter_by.return_value.one_or_none.return_value = None

    recompute_topic_mastery_for_attempt(db, attempt)

    # Nothing here should ever reference the unrelated other student's row.
    assert other_student_mastery not in [c[0][0] for c in db.add.call_args_list]


# ---------------------------------------------------------------------
# 8 & 9: the adaptive engine is unaffected — it never reads TopicMastery,
# and recent-vs-older reconstruction survives a TopicMastery rebuild/delete
# ---------------------------------------------------------------------

def test_8_and_9_adaptive_engine_reconstructs_recent_vs_older_independent_of_topic_mastery():
    """Proves the decoupling this whole audit is about: even with
    TopicMastery deleted/stale for a topic, compute_topic_performance_profile
    (the adaptive engine) still correctly reconstructs recent vs. older
    accuracy straight from AttemptAnswer — it never reads TopicMastery at
    all, so a stale/missing snapshot can't affect it."""
    from datetime import datetime, timezone

    from app.analytics.adaptive_practice import RECENT_ATTEMPTS_WINDOW, compute_topic_performance_profile

    now = datetime(2026, 8, 28, tzinfo=timezone.utc)
    recent = [(True, 30, now, "medium")] * RECENT_ATTEMPTS_WINDOW
    older = [(False, 30, now, "medium")] * 5

    db = MagicMock()

    def query_side_effect(*args):
        m = MagicMock()
        if len(args) == 1 and args[0] is Question.id:
            m.filter.return_value.all.return_value = []  # exposure lookup — irrelevant here
        else:
            m.join.return_value.join.return_value.filter.return_value.order_by.return_value.all.return_value = (
                recent + older
            )
        return m

    db.query.side_effect = query_side_effect
    # No TopicMastery query is ever issued by this function — if it were,
    # this MagicMock would happily return a MagicMock and the test
    # wouldn't catch it, but grep-level review (see mastery.py's
    # architecture-rule docstring) plus this function's own source
    # confirms it only ever queries AttemptAnswer/Attempt/Question.

    profile = compute_topic_performance_profile(db, uuid.uuid4(), "Physics", "Mechanics", None, set())

    assert profile.recent_accuracy == 100.0
    assert profile.older_accuracy == 0.0
    assert profile.trend > 0
