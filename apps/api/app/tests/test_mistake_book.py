"""Coverage for the Mistake Book (/mistakes): a read view over already-
persisted AttemptAnswer/Question/Option rows, not a separate table. Same
MagicMock/SimpleNamespace, no-real-DB style as test_student_security.py.

Root cause this replaces: /student/mistake-book was a fully static page
with a hardcoded "No mistakes logged yet" EmptyState — no fetch, no API
route, no query. The evaluation/report path (AttemptAnswer.is_correct,
already exercised by test_performance_report.py) was correct all along.
"""

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

from app.tests.router import get_mistake_book
from app.tests.service import list_student_mistakes


def _student(student_id=None):
    student = MagicMock()
    student.id = student_id or uuid.uuid4()
    return student


def _answer(question_id, attempt_id, test_id, selected_option_id, answered_at):
    return SimpleNamespace(
        question_id=question_id,
        attempt_id=attempt_id,
        selected_option_id=selected_option_id,
        is_correct=False,
        answered_at=answered_at,
        attempt=SimpleNamespace(test_id=test_id),
    )


def test_list_student_mistakes_dedupes_repeated_misses_keeping_the_latest():
    q1, q2 = uuid.uuid4(), uuid.uuid4()
    t0 = datetime(2026, 8, 20, 10, 0, 0, tzinfo=timezone.utc)

    # q1 missed twice (two different attempts); q2 missed once. Query is
    # ordered newest-first, same as the real order_by(AttemptAnswer.answered_at.desc()).
    newest_first_rows = [
        _answer(q1, uuid.uuid4(), uuid.uuid4(), uuid.uuid4(), t0 + timedelta(days=1)),  # q1, more recent miss
        _answer(q2, uuid.uuid4(), uuid.uuid4(), uuid.uuid4(), t0),
        _answer(q1, uuid.uuid4(), uuid.uuid4(), uuid.uuid4(), t0 - timedelta(days=1)),  # q1, older miss
    ]

    db = MagicMock()
    db.query.return_value.join.return_value.filter.return_value.options.return_value.order_by.return_value.all.return_value = (
        newest_first_rows
    )

    result = list_student_mistakes(db, uuid.uuid4())

    by_question = {row.question_id: (row, count) for row, count in result}
    assert len(result) == 2  # one entry per distinct question, not per occurrence
    assert by_question[q1][1] == 2  # missed twice
    assert by_question[q1][0].answered_at == t0 + timedelta(days=1)  # kept the more recent miss
    assert by_question[q2][1] == 1


def test_list_student_mistakes_empty_when_nothing_missed():
    db = MagicMock()
    db.query.return_value.join.return_value.filter.return_value.options.return_value.order_by.return_value.all.return_value = (
        []
    )
    assert list_student_mistakes(db, uuid.uuid4()) == []


def _question_with_options(subject="Physics", chapter="Kinematics", difficulty="medium"):
    question_id = uuid.uuid4()
    wrong_option = SimpleNamespace(id=uuid.uuid4(), content="2 m/s", label="A", is_correct=False)
    right_option = SimpleNamespace(id=uuid.uuid4(), content="4 m/s", label="B", is_correct=True)
    question = SimpleNamespace(
        id=question_id,
        subject=subject,
        chapter=chapter,
        topic="Speed",
        difficulty=difficulty,
        question_type="single_correct",
        stem_text="A body moves at...",
        extra={"answer_key": {"explanation": "Because v = d/t."}},
        source_page_image_url="uploads/q1.png",
        options=[wrong_option, right_option],
    )
    return question, wrong_option, right_option


def test_get_mistake_book_returns_own_wrong_answers_with_selected_and_correct_options(monkeypatch):
    student = _student()
    question, wrong_option, right_option = _question_with_options()
    test_id, attempt_id = uuid.uuid4(), uuid.uuid4()
    answered_at = datetime(2026, 8, 20, 12, 0, 0, tzinfo=timezone.utc)

    answer = _answer(question.id, attempt_id, test_id, wrong_option.id, answered_at)

    monkeypatch.setattr(
        "app.tests.router.list_student_mistakes",
        lambda db, student_id: [(answer, 1)],
    )
    monkeypatch.setattr("app.tests.router.storage.presigned_url", lambda key: f"https://cdn.example/{key}")

    db = MagicMock()
    db.query.return_value.options.return_value.filter.return_value = [question]

    response = get_mistake_book(student=student, db=db)

    assert response.total == 1
    item = response.items[0]
    assert item.question_id == str(question.id)
    assert item.test_id == str(test_id)
    assert item.attempt_id == str(attempt_id)
    assert item.subject == "Physics"
    assert item.selected_option_content == "2 m/s"
    assert item.selected_option_label == "A"
    assert item.correct_option_content == "4 m/s"
    assert item.correct_option_label == "B"
    assert item.explanation == "Because v = d/t."
    assert item.times_wrong == 1
    # image_url stays None: crop_source isn't "manual"/"embedded" here.
    assert item.image_url is None


def test_get_mistake_book_empty_when_student_has_no_wrong_answers(monkeypatch):
    student = _student()
    monkeypatch.setattr("app.tests.router.list_student_mistakes", lambda db, student_id: [])

    response = get_mistake_book(student=student, db=MagicMock())

    assert response.items == []
    assert response.total == 0
