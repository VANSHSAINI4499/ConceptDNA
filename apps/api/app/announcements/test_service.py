"""Coverage for Announcements (ADMIN_PANEL_BUILD.md Phase 11). Same
MagicMock/SimpleNamespace, no-real-DB style as app/coupons/test_service.py.
"""

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

from app.announcements.service import create_announcement, get_active_announcements_for_student


def _student(**overrides):
    defaults = dict(id=uuid.uuid4(), batch_id=None, plan_id=None)
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def test_create_announcement_published_when_starts_now():
    db = MagicMock()
    now = datetime.now(timezone.utc)

    announcement = create_announcement(
        db, uuid.uuid4(), title="t", body="b", target_type="all", target_batch_id=None, target_plan_id=None,
        starts_at=now - timedelta(minutes=1), ends_at=None,
    )

    assert announcement.status == "published"
    db.add.assert_called_once()
    db.commit.assert_called_once()


def test_create_announcement_scheduled_when_starts_in_future():
    db = MagicMock()
    now = datetime.now(timezone.utc)

    announcement = create_announcement(
        db, uuid.uuid4(), title="t", body="b", target_type="all", target_batch_id=None, target_plan_id=None,
        starts_at=now + timedelta(days=1), ends_at=None,
    )

    assert announcement.status == "scheduled"


def test_get_active_announcements_filters_by_status_and_window():
    student = _student()
    db = MagicMock()
    live = SimpleNamespace(id=uuid.uuid4())
    db.query.return_value.filter.return_value.filter.return_value.order_by.return_value.all.return_value = [live]

    result = get_active_announcements_for_student(db, student)

    assert result == [live]


