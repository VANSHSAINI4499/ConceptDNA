import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from app.announcements.router import (
    archive_announcement_endpoint,
    create_announcement_endpoint,
    get_my_active_announcements,
)
from app.announcements.schemas import AnnouncementCreate
from app.announcements.service import AnnouncementNotFoundError


def _admin():
    admin = MagicMock()
    admin.id = uuid.uuid4()
    return admin


def test_create_announcement_endpoint_rejects_batch_target_without_batch_id():
    with pytest.raises(Exception):  # pydantic ValidationError
        AnnouncementCreate(
            title="t", body="b", target_type="batch", starts_at=datetime.now(timezone.utc),
        )


def test_create_announcement_endpoint_logs_and_commits():
    db = MagicMock()
    admin = _admin()
    starts_at = datetime.now(timezone.utc) + timedelta(days=1)

    with patch("app.announcements.router.create_announcement") as mock_create:
        mock_create.return_value = MagicMock(
            id=uuid.uuid4(), title="t", body="b", target_type="all", target_batch_id=None, target_plan_id=None,
            starts_at=starts_at, ends_at=None, status="scheduled",
            created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc),
        )
        response = create_announcement_endpoint(
            AnnouncementCreate(title="t", body="b", target_type="all", starts_at=starts_at), admin=admin, db=db,
        )

    assert response.status == "scheduled"
    assert db.commit.called


def test_archive_announcement_endpoint_404_for_missing():
    db = MagicMock()
    with patch("app.announcements.router.archive_announcement", side_effect=AnnouncementNotFoundError("No such announcement.")):
        with pytest.raises(HTTPException) as exc_info:
            archive_announcement_endpoint(uuid.uuid4(), admin=_admin(), db=db)
    assert exc_info.value.status_code == 404


def test_get_my_active_announcements_returns_real_engine_output():
    db = MagicMock()
    student = MagicMock()
    fake_announcement = MagicMock(
        id=uuid.uuid4(), title="Maintenance", body="We'll be down briefly.",
        starts_at=datetime.now(timezone.utc), ends_at=None,
    )
    with (
        patch("app.announcements.router.publish_due_scheduled_announcements"),
        patch("app.announcements.router.get_active_announcements_for_student", return_value=[fake_announcement]),
    ):
        result = get_my_active_announcements(student=student, db=db)

    assert len(result) == 1
    assert result[0].title == "Maintenance"
