import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from app.support_tickets.router import create_ticket_endpoint, get_my_ticket, reply_to_ticket, update_ticket_endpoint
from app.support_tickets.schemas import CreateTicketRequest, ReplyRequest, UpdateTicketRequest
from app.support_tickets.service import TicketNotFoundError


def _admin():
    admin = MagicMock()
    admin.id = uuid.uuid4()
    return admin


def _student(**overrides):
    defaults = dict(id=uuid.uuid4(), full_name="Ananya R.")
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def test_create_ticket_endpoint_returns_thread_with_opening_message():
    student = _student()
    ticket = SimpleNamespace(
        id=uuid.uuid4(), student_id=student.id, subject="Help", status="open", priority="medium",
        assigned_to=None, sla_due_at=datetime.now(timezone.utc), resolved_at=None,
        created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc),
    )
    db = MagicMock()

    with (
        patch("app.support_tickets.router.create_ticket", return_value=ticket),
        patch("app.support_tickets.router._messages", return_value=[]) ,
    ):
        response = create_ticket_endpoint(CreateTicketRequest(subject="Help", body="It's broken"), student=student, db=db)

    assert response.subject == "Help"
    assert response.student_name == "Ananya R."


def test_get_my_ticket_404_when_ticket_belongs_to_another_student():
    student = _student()
    other_students_ticket = SimpleNamespace(student_id=uuid.uuid4())
    db = MagicMock()
    db.get.return_value = other_students_ticket

    with pytest.raises(HTTPException) as exc_info:
        get_my_ticket(uuid.uuid4(), student=student, db=db)
    assert exc_info.value.status_code == 404


def test_reply_to_ticket_404_for_unknown_ticket():
    db = MagicMock()
    with patch("app.support_tickets.router.add_message", side_effect=TicketNotFoundError("No such ticket.")):
        with pytest.raises(HTTPException) as exc_info:
            reply_to_ticket(uuid.uuid4(), ReplyRequest(body="reply"), admin=_admin(), db=db)
    assert exc_info.value.status_code == 404


def test_update_ticket_endpoint_logs_status_change():
    db = MagicMock()
    admin = _admin()
    student = _student()
    ticket = SimpleNamespace(
        id=uuid.uuid4(), student_id=student.id, subject="Help", status="resolved", priority="medium",
        assigned_to=None, sla_due_at=datetime.now(timezone.utc), resolved_at=datetime.now(timezone.utc),
        created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc),
    )
    db.get.side_effect = lambda model, id_: ticket if id_ == ticket.id else (student if id_ == student.id else None)

    with (
        patch("app.support_tickets.router.update_ticket"),
        patch("app.support_tickets.router._messages", return_value=[]),
    ):
        response = update_ticket_endpoint(ticket.id, UpdateTicketRequest(status="resolved"), admin=admin, db=db)

    assert response.status == "resolved"
    assert db.commit.called
