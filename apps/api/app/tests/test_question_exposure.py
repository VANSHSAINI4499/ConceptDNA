"""Coverage for Phase 7's question-exposure avoidance (phases_of_question.md):
a question already shown to a student is avoided by default in new
selections, falling back to a repeat only when fresh supply can't fill
the request — never a silent, unlogged default, and never solved by
deleting question records. Same MagicMock/SimpleNamespace, no-real-DB
style as test_diagnostic_allocation.py.
"""

import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.tests.models import Test, TestQuestion
from app.tests.service import (
    InsufficientQuestionsError,
    _partition_seen,
    _sample_preferring_unseen,
    _seen_question_ids,
    _select_questions,
)


def _question(question_id=None):
    return SimpleNamespace(id=question_id or uuid.uuid4())


def test_partition_seen_splits_by_membership():
    q1, q2, q3 = _question(), _question(), _question()
    unseen, seen = _partition_seen([q1, q2, q3], {q2.id})
    assert unseen == [q1, q3]
    assert seen == [q2]


def test_sample_preferring_unseen_never_touches_seen_pool_when_enough_fresh_supply():
    unseen = [_question() for _ in range(5)]
    seen = [_question() for _ in range(5)]
    result = _sample_preferring_unseen(unseen, seen, 3, context="test")
    assert len(result) == 3
    assert all(q in unseen for q in result)


def test_sample_preferring_unseen_falls_back_to_repeats_for_the_shortfall_only():
    unseen = [_question() for _ in range(2)]
    seen = [_question() for _ in range(5)]
    result = _sample_preferring_unseen(unseen, seen, 4, context="test")
    assert len(result) == 4
    # every unseen question is used before any repeat is reached for
    assert all(q in unseen for q in unseen)
    assert sum(1 for q in result if q in unseen) == 2
    assert sum(1 for q in result if q in seen) == 2


def test_sample_preferring_unseen_raises_when_truly_insufficient_even_with_repeats():
    unseen = [_question()]
    seen = [_question()]
    with pytest.raises(InsufficientQuestionsError):
        _sample_preferring_unseen(unseen, seen, 5, context="subject='Physics'")


def test_select_questions_prefers_unseen_by_default():
    unseen_q = _question()
    seen_q = _question()
    db = MagicMock()
    # difficulty=None here keeps _candidates' query chain to a single
    # .filter(...).all() call — matching what's mocked below.
    db.query.return_value.filter.return_value.all.return_value = [unseen_q, seen_q]

    result = _select_questions(
        db, standard="11th", subject="Physics", chapter=None, topic=None, difficulty=None, count=1,
        seen_question_ids={seen_q.id},
    )
    assert result == [unseen_q]


def test_select_questions_falls_back_to_seen_when_unseen_pool_is_short():
    unseen_q = _question()
    seen_q = _question()
    db = MagicMock()
    db.query.return_value.filter.return_value.all.return_value = [unseen_q, seen_q]

    result = _select_questions(
        db, standard="11th", subject="Physics", chapter=None, topic=None, difficulty=None, count=2,
        seen_question_ids={seen_q.id},
    )
    assert {q.id for q in result} == {unseen_q.id, seen_q.id}


def test_select_questions_with_no_seen_ids_behaves_exactly_as_before():
    q1, q2 = _question(), _question()
    db = MagicMock()
    db.query.return_value.filter.return_value.all.return_value = [q1, q2]

    result = _select_questions(
        db, standard="11th", subject="Physics", chapter=None, topic=None, difficulty=None, count=2,
    )
    assert {q.id for q in result} == {q1.id, q2.id}


def test_seen_question_ids_queries_every_test_question_for_this_student_only():
    student_id = uuid.uuid4()
    q1_id, q2_id = uuid.uuid4(), uuid.uuid4()

    db = MagicMock()
    db.query.return_value.join.return_value.filter.return_value.all.return_value = [(q1_id,), (q2_id,)]

    result = _seen_question_ids(db, student_id)

    assert result == {q1_id, q2_id}
    db.query.assert_called_with(TestQuestion.question_id)
    # Not comparing the join condition by equality — Test.id ==
    # TestQuestion.test_id builds a fresh SQLAlchemy BinaryExpression each
    # time it's evaluated, and `==` on two of those builds a third
    # expression object rather than a bool. Checking the joined model is
    # enough to confirm this joins Test, not some other table.
    join_args = db.query.return_value.join.call_args[0]
    assert join_args[0] is Test


def test_seen_question_ids_empty_for_a_student_with_no_tests():
    db = MagicMock()
    db.query.return_value.join.return_value.filter.return_value.all.return_value = []
    assert _seen_question_ids(db, uuid.uuid4()) == set()
