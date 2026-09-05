import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from app.notifications.router import (
    create_template,
    mark_notification_read,
    send_notification_endpoint,
)
from app.notifications.schemas import NotificationTemplateCreate, SendNotificationRequest
from app.notifications.service import TargetNotFoundError


def _admin():
    admin = MagicMock()
    admin.id = uuid.uuid4()
    return admin


def _student():
    s = MagicMock()
    s.id = uuid.uuid4()
    return s


def _simulate_refresh(db: MagicMock) -> None:
    def _refresh(obj):
        now = datetime(2026, 9, 5, tzinfo=timezone.utc)
        if getattr(obj, "is_active", None) is None:
            obj.is_active = True
        if getattr(obj, "created_at", None) is None:
            obj.created_at = now
        if getattr(obj, "updated_at", None) is None:
            obj.updated_at = now

    db.refresh.side_effect = _refresh


def test_create_template_adds_and_commits():
    db = MagicMock()
    _simulate_refresh(db)

    response = create_template(
        NotificationTemplateCreate(name="Welcome", subject="Hi", body_html="<p>Hi</p>"), admin=_admin(), db=db,
    )

    assert db.add.called
    assert response.name == "Welcome"


def test_send_notification_endpoint_maps_invalid_target_to_422():
    db = MagicMock()
    with patch("app.notifications.router.send_notification", side_effect=TargetNotFoundError("No such student.")):
        with pytest.raises(HTTPException) as exc_info:
            send_notification_endpoint(
                SendNotificationRequest(target_type="student", target_id=str(uuid.uuid4()), subject="Hi", body_html="<p>Hi</p>"),
                admin=_admin(), db=db,
            )
    assert exc_info.value.status_code == 422


def test_send_notification_endpoint_logs_and_fetches_detail():
    db = MagicMock()
    admin = _admin()
    fake_notification = SimpleNamespace(id=uuid.uuid4())

    with (
        patch("app.notifications.router.send_notification", return_value=fake_notification),
        patch("app.notifications.router.get_notification", return_value="detail") as mock_get_detail,
    ):
        result = send_notification_endpoint(
            SendNotificationRequest(target_type="all", subject="Hi", body_html="<p>Hi</p>"), admin=admin, db=db,
        )

    assert result == "detail"
    mock_get_detail.assert_called_once_with(fake_notification.id, admin=admin, db=db)
    assert db.commit.called


def test_mark_notification_read_404_for_unknown_delivery():
    db = MagicMock()
    with patch("app.notifications.router.mark_delivery_read", side_effect=TargetNotFoundError("No such notification.")):
        with pytest.raises(HTTPException) as exc_info:
            mark_notification_read(uuid.uuid4(), student=_student(), db=db)
    assert exc_info.value.status_code == 404
