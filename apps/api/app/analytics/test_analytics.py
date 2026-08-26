import uuid
from datetime import datetime
from unittest.mock import MagicMock
import pytest

from app.analytics.service import compute_student_analytics
from app.auth.models import Profile
from app.questions.models import Question
from app.tests.models import Attempt, AttemptAnswer, Test


def _make_student(user_id: uuid.UUID | None = None) -> Profile:
    student = MagicMock(spec=Profile)
    student.id = user_id or uuid.uuid4()
    student.role = "student"
    return student


def test_analytics_returns_clean_baseline_for_new_student():
    student = _make_student()
    db = MagicMock()
    mock_query = MagicMock()
    mock_options = MagicMock()
    mock_filtered = MagicMock()

    db.query.return_value = mock_query
    mock_query.options.return_value = mock_options
    mock_options.filter.return_value = mock_filtered
    mock_filtered.order_by.return_value.all.return_value = []

    res = compute_student_analytics(db, student.id)

    assert res.overall.tests_completed == 0
    assert res.overall.questions_attempted == 0
    assert res.overall.accuracy_percentage is None
    assert res.overall.average_score is None
    assert len(res.subjects) == 4
    assert res.progression == []


def test_analytics_aggregates_only_submitted_attempts_for_authenticated_student():
    student_a = _make_student()

    db = MagicMock()
    mock_query = MagicMock()
    mock_options = MagicMock()
    mock_filtered = MagicMock()

    db.query.return_value = mock_query
    mock_query.options.return_value = mock_options
    mock_options.filter.return_value = mock_filtered

    # Mock Test & Attempt for Student A
    test = MagicMock(spec=Test)
    test.id = uuid.uuid4()
    test.test_type = "practice"
    test.config = {"marking_scheme": {"correct": 4, "wrong": -1}}
    test.questions = [MagicMock(), MagicMock()]

    q1_id = uuid.uuid4()
    q2_id = uuid.uuid4()

    q1 = MagicMock(spec=Question)
    q1.id = q1_id
    q1.subject = "Physics"
    q1.chapter = "Kinematics"
    q1.topic = "Projectile Motion"
    q1.difficulty = "medium"

    q2 = MagicMock(spec=Question)
    q2.id = q2_id
    q2.subject = "Physics"
    q2.chapter = "Kinematics"
    q2.topic = "Relative Velocity"
    q2.difficulty = "easy"

    ans1 = MagicMock(spec=AttemptAnswer)
    ans1.question_id = q1_id
    ans1.selected_option_id = uuid.uuid4()
    ans1.is_correct = True
    ans1.time_spent_seconds = 45

    ans2 = MagicMock(spec=AttemptAnswer)
    ans2.question_id = q2_id
    ans2.selected_option_id = uuid.uuid4()
    ans2.is_correct = False
    ans2.time_spent_seconds = 65

    # Unanswered question (should not be counted in attempted/accuracy)
    ans3 = MagicMock(spec=AttemptAnswer)
    ans3.question_id = uuid.uuid4()
    ans3.selected_option_id = None
    ans3.is_correct = None
    ans3.time_spent_seconds = None

    attempt = MagicMock(spec=Attempt)
    attempt.id = uuid.uuid4()
    attempt.student_id = student_a.id
    attempt.status = "submitted"
    attempt.score = 3.0  # (+4 - 1 = 3)
    attempt.submitted_at = datetime(2026, 8, 9, 12, 0, 0)
    attempt.test = test
    attempt.answers = [ans1, ans2, ans3]

    mock_filtered.order_by.return_value.all.return_value = [attempt]

    # Mock query for Question details
    def query_side_effect(model):
        m = MagicMock()
        if model == Question:
            m.filter.return_value.all.return_value = [q1, q2]
            return m
        m.options.return_value = mock_options
        return m

    db.query.side_effect = query_side_effect

    res = compute_student_analytics(db, student_a.id)

    assert res.overall.tests_completed == 1
    assert res.overall.questions_attempted == 2  # ans3 was unanswered
    assert res.overall.questions_correct == 1
    assert res.overall.accuracy_percentage == 50.0  # 1 / 2 = 50%
    assert res.overall.average_score == 3.0
    assert res.overall.average_time_per_question_seconds == 55.0  # (45 + 65) / 2

    # Subject checks
    physics = next(s for s in res.subjects if s.subject == "Physics")
    assert physics.questions_attempted == 2
    assert physics.questions_correct == 1
    assert physics.accuracy_percentage == 50.0
    assert physics.average_time_seconds == 55.0

    # Difficulty checks
    easy = next(d for d in res.difficulties if d.difficulty == "easy")
    assert easy.questions_attempted == 1
    assert easy.questions_correct == 0
    assert easy.accuracy_percentage == 0.0

    medium = next(d for d in res.difficulties if d.difficulty == "medium")
    assert medium.questions_attempted == 1
    assert medium.questions_correct == 1
    assert medium.accuracy_percentage == 100.0

    # Progression checks
    assert len(res.progression) == 1
    assert res.progression[0].score == 3.0
    assert res.progression[0].accuracy_percentage == 50.0
    assert res.progression[0].time_spent_seconds == 110
    assert res.progression[0].subject is None  # test.config has no "subject" key here
    assert res.progression[0].question_count == 2  # len(test.questions)


def test_progression_carries_the_practice_subject_and_excludes_it_when_nothing_answered():
    """Regression coverage for the Progress page (previously a fully static
    page, never wired to this data at all): a practice test's chosen
    subject must flow through to TestProgressionItem so /student/progress
    can group/label points the same way Test History already does
    (history-client.tsx's `config.subject || "All Subjects"`), and a
    diagnostic with zero answered questions must come back with
    accuracy_percentage=None so the Progress page can exclude it rather
    than plotting a fabricated 0%."""
    student = _make_student()

    db = MagicMock()
    mock_query = MagicMock()
    mock_options = MagicMock()
    mock_filtered = MagicMock()
    db.query.return_value = mock_query
    mock_query.options.return_value = mock_options
    mock_options.filter.return_value = mock_filtered

    physics_test = MagicMock(spec=Test)
    physics_test.id = uuid.uuid4()
    physics_test.test_type = "practice"
    physics_test.config = {"subject": "Physics", "marking_scheme": {"correct": 4, "wrong": -1}}
    physics_test.questions = [MagicMock()]

    diagnostic_test = MagicMock(spec=Test)
    diagnostic_test.id = uuid.uuid4()
    diagnostic_test.test_type = "diagnostic"
    diagnostic_test.config = {"marking_scheme": {"correct": 4, "wrong": -1}}
    diagnostic_test.questions = [MagicMock() for _ in range(40)]

    physics_attempt = MagicMock(spec=Attempt)
    physics_attempt.id = uuid.uuid4()
    physics_attempt.student_id = student.id
    physics_attempt.status = "submitted"
    physics_attempt.score = 3.0
    physics_attempt.submitted_at = datetime(2026, 8, 26, 10, 0, 0)
    physics_attempt.test = physics_test
    physics_attempt.answers = []  # not relevant to this assertion

    diagnostic_attempt = MagicMock(spec=Attempt)
    diagnostic_attempt.id = uuid.uuid4()
    diagnostic_attempt.student_id = student.id
    diagnostic_attempt.status = "submitted"
    diagnostic_attempt.score = 25.0
    diagnostic_attempt.submitted_at = datetime(2026, 8, 26, 11, 0, 0)
    diagnostic_attempt.test = diagnostic_test
    diagnostic_attempt.answers = []  # nothing actually answered

    mock_filtered.order_by.return_value.all.return_value = [physics_attempt, diagnostic_attempt]

    def query_side_effect(model):
        m = MagicMock()
        if model == Question:
            m.filter.return_value.all.return_value = []
            return m
        m.options.return_value = mock_options
        return m

    db.query.side_effect = query_side_effect

    res = compute_student_analytics(db, student.id)

    by_test_type = {p.test_type: p for p in res.progression}
    assert by_test_type["practice"].subject == "Physics"
    assert by_test_type["diagnostic"].subject is None
    # Zero answered questions -> no usable accuracy, not a fabricated 0%.
    assert by_test_type["diagnostic"].accuracy_percentage is None
    assert by_test_type["practice"].question_count == 1
    assert by_test_type["diagnostic"].question_count == 40
