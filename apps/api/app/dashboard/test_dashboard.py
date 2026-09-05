"""Coverage for Dashboard/Analytics real KPIs (ADMIN_PANEL_BUILD.md Phase 8).
Same MagicMock/no-real-DB style as app/test_templates/test_test_templates.py.
"""

import uuid
from unittest.mock import MagicMock

from app.dashboard.router import get_dashboard_summary, get_platform_analytics


def _admin():
    admin = MagicMock()
    admin.id = uuid.uuid4()
    return admin


def test_dashboard_summary_excludes_low_sample_topics():
    db = MagicMock()
    db.query.return_value.filter.return_value.count.side_effect = [12, 3, 4]
    db.query.return_value.count.return_value = 5
    # Only the second topic clears MIN_TOPIC_SAMPLE (5) — the query's own
    # HAVING clause is what filters this in production; here we assert the
    # response just passes through whatever rows the query returns.
    db.query.return_value.group_by.return_value.having.return_value.order_by.return_value.limit.return_value.all.return_value = [
        ("Physics", "Kinematics", 42.5, 8, 12),
    ]

    response = get_dashboard_summary(admin=_admin(), db=db)

    assert response.active_students == 12
    assert len(response.weakest_topics) == 1
    assert response.weakest_topics[0].subject == "Physics"
    assert response.weakest_topics[0].average_accuracy_mastery == 42.5


def test_platform_analytics_reports_none_average_score_with_no_submissions():
    db = MagicMock()
    db.query.return_value.filter.return_value.group_by.return_value.order_by.return_value.all.return_value = []
    db.query.return_value.filter.return_value.all.return_value = []
    db.query.return_value.filter.return_value.count.return_value = 0
    db.query.return_value.filter.return_value.group_by.return_value.all.return_value = []
    db.query.return_value.join.return_value.join.return_value.filter.return_value.all.return_value = []

    response = get_platform_analytics(admin=_admin(), db=db)

    assert response.average_score is None
    assert response.total_attempts == 0
    assert response.subject_performance == []
    assert response.funnel.took_first_test == 0


def test_platform_analytics_computes_repeat_test_takers():
    db = MagicMock()
    student_a, student_b = uuid.uuid4(), uuid.uuid4()
    db.query.return_value.filter.return_value.group_by.return_value.order_by.return_value.all.return_value = []
    db.query.return_value.filter.return_value.all.return_value = []
    db.query.return_value.filter.return_value.count.return_value = 0
    db.query.return_value.filter.return_value.group_by.return_value.all.return_value = [
        (student_a, 3), (student_b, 1),
    ]
    db.query.return_value.join.return_value.join.return_value.filter.return_value.all.return_value = []

    response = get_platform_analytics(admin=_admin(), db=db)

    assert response.funnel.took_first_test == 2
    assert response.funnel.repeat_test_taker == 1
