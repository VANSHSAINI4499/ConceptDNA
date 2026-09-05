"""Coverage for Question Bank / Question Analytics (ADMIN_PANEL_BUILD.md
Phase 6). Same MagicMock/no-real-DB style as app/admin/test_ai_question_studio.py.
"""

import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from app.admin.router import (
    _compute_discrimination,
    get_chapter_coverage,
    get_question_analytics,
    get_question_usage,
    retire_question,
    unretire_question,
)


def _admin():
    admin = MagicMock()
    admin.id = uuid.uuid4()
    return admin


def test_retire_question_sets_flag_never_deletes():
    db = MagicMock()
    question = SimpleNamespace(id=uuid.uuid4(), is_retired=False)
    db.get.return_value = question
    with patch("app.admin.router._question_detail_response", return_value=None):
        retire_question(question.id, admin=_admin(), db=db)
    assert question.is_retired is True
    assert db.delete.called is False


def test_unretire_question_clears_flag():
    db = MagicMock()
    question = SimpleNamespace(id=uuid.uuid4(), is_retired=True)
    db.get.return_value = question
    with patch("app.admin.router._question_detail_response", return_value=None):
        unretire_question(question.id, admin=_admin(), db=db)
    assert question.is_retired is False


def test_retire_question_404_for_missing_question():
    db = MagicMock()
    db.get.return_value = None
    with pytest.raises(HTTPException) as exc_info:
        retire_question(uuid.uuid4(), admin=_admin(), db=db)
    assert exc_info.value.status_code == 404


def test_get_question_usage_counts_tests_and_attempt_answers():
    db = MagicMock()
    question = SimpleNamespace(id=uuid.uuid4())
    db.get.return_value = question
    db.query.return_value.filter.return_value.count.side_effect = [3, 17]

    response = get_question_usage(question.id, admin=_admin(), db=db)

    assert response.test_count == 3
    assert response.attempt_answer_count == 17


def test_compute_discrimination_none_below_minimum_sample():
    assert _compute_discrimination([(True, 500.0)] * 5) is None


def test_compute_discrimination_perfect_separation():
    # Top scorers all correct, bottom scorers all wrong -> discrimination = 1.0
    scored = [(True, 700.0)] * 5 + [(False, 700.0)] * 5 + [(False, 200.0)] * 5 + [(True, 200.0)] * 5
    # Rebuild cleanly: 10 high scorers (all correct), 10 low scorers (all wrong).
    scored = [(True, 700.0 - i) for i in range(10)] + [(False, 200.0 - i) for i in range(10)]
    result = _compute_discrimination(scored)
    assert result == pytest.approx(1.0)


def test_question_analytics_reports_none_accuracy_for_unanswered_question():
    db = MagicMock()
    question = SimpleNamespace(
        id=uuid.uuid4(), stem_text="Q1", subject="Physics", chapter="Kinematics", difficulty="medium",
        created_at="2026-09-05T00:00:00Z",
    )
    db.query.return_value.filter.return_value.count.return_value = 1
    db.query.return_value.filter.return_value.order_by.return_value.offset.return_value.limit.return_value.all.return_value = [question]
    db.query.return_value.join.return_value.filter.return_value.all.return_value = []

    class FakeParams:
        page = 1
        page_size = 20
        offset = 0

    response = get_question_analytics(
        subject=None, chapter=None, difficulty=None, params=FakeParams(), admin=_admin(), db=db
    )

    assert response.items[0].times_served == 0
    assert response.items[0].accuracy is None
    assert response.items[0].average_time_seconds is None


def test_chapter_coverage_flags_low_count_chapters_as_gaps():
    db = MagicMock()
    subject = SimpleNamespace(id=uuid.uuid4(), name="Physics")
    chapter_low = SimpleNamespace(id=uuid.uuid4(), name="Rare Topic", subject_id=subject.id, is_active=True)
    chapter_high = SimpleNamespace(id=uuid.uuid4(), name="Common Topic", subject_id=subject.id, is_active=True)

    db.query.return_value.filter.return_value.all.return_value = [chapter_low, chapter_high]
    db.query.return_value.all.return_value = [subject]
    db.query.return_value.filter.return_value.group_by.return_value.all.return_value = [
        ("Rare Topic", 1), ("Common Topic", 20),
    ]

    items = get_chapter_coverage(admin=_admin(), db=db)

    by_name = {i.chapter_name: i for i in items}
    assert by_name["Rare Topic"].is_gap is True
    assert by_name["Common Topic"].is_gap is False
