"""Coverage for Notifications (ADMIN_PANEL_BUILD.md Phase 11). Same
MagicMock/SimpleNamespace, no-real-DB, no-real-email-send style as
app/billing/test_service.py (mocks send_email, never calls it).
"""

import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.notifications.service import (
    TargetNotFoundError,
    TemplateNotFoundError,
    mark_delivery_read,
    send_notification,
)
from app.services.email import EmailError


def _student(**overrides):
    defaults = dict(id=uuid.uuid4(), email="s@example.com", role="student", is_active=True, batch_id=None)
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def test_send_notification_to_single_student_calls_send_email():
    student = _student()
    db = MagicMock()
    db.get.return_value = student

    with patch("app.notifications.service.send_email") as mock_send:
        notification = send_notification(
            db, uuid.uuid4(), target_type="student", target_id=student.id, template_id=None,
            subject="Hi", body_html="<p>Hi</p>",
        )

    mock_send.assert_called_once_with(to=student.email, subject="Hi", html="<p>Hi</p>")
    assert notification.subject == "Hi"
    added_deliveries = [c[0][0] for c in db.add.call_args_list if hasattr(c[0][0], "status")]
    assert len(added_deliveries) == 1
    assert added_deliveries[0].status == "sent"


def test_send_notification_to_student_raises_for_unknown_student():
    db = MagicMock()
    db.get.return_value = None
    with pytest.raises(TargetNotFoundError):
        send_notification(
            db, uuid.uuid4(), target_type="student", target_id=uuid.uuid4(), template_id=None,
            subject="Hi", body_html="<p>Hi</p>",
        )


def test_send_notification_to_batch_raises_for_unknown_batch():
    db = MagicMock()
    db.get.return_value = None
    with pytest.raises(TargetNotFoundError):
        send_notification(
            db, uuid.uuid4(), target_type="batch", target_id=uuid.uuid4(), template_id=None,
            subject="Hi", body_html="<p>Hi</p>",
        )


def test_send_notification_to_batch_emails_every_active_student_in_it():
    batch = SimpleNamespace(id=uuid.uuid4())
    students = [_student(), _student()]
    db = MagicMock()
    db.get.return_value = batch
    db.query.return_value.filter.return_value.filter.return_value.all.return_value = students

    with patch("app.notifications.service.send_email") as mock_send:
        send_notification(
            db, uuid.uuid4(), target_type="batch", target_id=batch.id, template_id=None,
            subject="Hi", body_html="<p>Hi</p>",
        )

    assert mock_send.call_count == 2


def test_send_notification_to_all_students():
    students = [_student(), _student(), _student()]
    db = MagicMock()
    db.query.return_value.filter.return_value.all.return_value = students

    with patch("app.notifications.service.send_email") as mock_send:
        send_notification(
            db, uuid.uuid4(), target_type="all", target_id=None, template_id=None,
            subject="Hi", body_html="<p>Hi</p>",
        )

    assert mock_send.call_count == 3


def test_send_notification_records_failed_delivery_without_blocking_others():
    students = [_student(), _student()]
    db = MagicMock()
    db.query.return_value.filter.return_value.all.return_value = students

    with patch("app.notifications.service.send_email", side_effect=[EmailError("no key configured"), None]):
        send_notification(
            db, uuid.uuid4(), target_type="all", target_id=None, template_id=None,
            subject="Hi", body_html="<p>Hi</p>",
        )

    added_deliveries = [c[0][0] for c in db.add.call_args_list if hasattr(c[0][0], "status")]
    assert added_deliveries[0].status == "failed"
    assert added_deliveries[0].error_message == "no key configured"
    assert added_deliveries[1].status == "sent"


def test_send_notification_uses_template_when_no_ad_hoc_body_given():
    template = SimpleNamespace(id=uuid.uuid4(), subject="Template subject", body_html="<p>Template body</p>")
    student = _student()
    db = MagicMock()
    db.get.side_effect = lambda model, id_: template if id_ == template.id else student

    with patch("app.notifications.service.send_email") as mock_send:
        notification = send_notification(
            db, uuid.uuid4(), target_type="student", target_id=student.id, template_id=template.id,
            subject=None, body_html=None,
        )

    assert notification.subject == "Template subject"
    mock_send.assert_called_once_with(to=student.email, subject="Template subject", html="<p>Template body</p>")


def test_send_notification_raises_for_unknown_template():
    db = MagicMock()
    db.get.return_value = None
    with pytest.raises(TemplateNotFoundError):
        send_notification(
            db, uuid.uuid4(), target_type="all", target_id=None, template_id=uuid.uuid4(),
            subject=None, body_html=None,
        )


def test_mark_delivery_read_transitions_sent_to_read():
    delivery = SimpleNamespace(id=uuid.uuid4(), status="sent", read_at=None)
    db = MagicMock()
    db.query.return_value.filter.return_value.one_or_none.return_value = delivery

    result = mark_delivery_read(db, uuid.uuid4(), delivery.id)

    assert result.status == "read"
    assert result.read_at is not None
    db.commit.assert_called_once()


def test_mark_delivery_read_is_idempotent_for_already_read():
    delivery = SimpleNamespace(id=uuid.uuid4(), status="read", read_at="already-set")
    db = MagicMock()
    db.query.return_value.filter.return_value.one_or_none.return_value = delivery

    result = mark_delivery_read(db, uuid.uuid4(), delivery.id)

    assert result.read_at == "already-set"  # untouched
    db.commit.assert_not_called()


def test_mark_delivery_read_raises_for_unknown_delivery():
    db = MagicMock()
    db.query.return_value.filter.return_value.one_or_none.return_value = None
    with pytest.raises(TargetNotFoundError):
        mark_delivery_read(db, uuid.uuid4(), uuid.uuid4())
