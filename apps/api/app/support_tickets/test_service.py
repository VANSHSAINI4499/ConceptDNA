"""Coverage for Support Tickets (ADMIN_PANEL_BUILD.md Phase 11). Same
MagicMock/no-real-DB style as app/billing/test_service.py.
"""

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.support_tickets.service import SLA_HOURS_BY_PRIORITY, TicketNotFoundError, add_message, create_ticket, update_ticket


def test_create_ticket_sets_sla_from_priority():
    db = MagicMock()
    before = datetime.now(timezone.utc)

    ticket = create_ticket(db, uuid.uuid4(), "Can't access my test", "It won't load", "urgent")

    expected = before + timedelta(hours=SLA_HOURS_BY_PRIORITY["urgent"])
    assert abs((ticket.sla_due_at - expected).total_seconds()) < 5
    # one add for the ticket, one for the opening student message
    assert db.add.call_count == 2


def test_create_ticket_defaults_unknown_priority_to_medium_sla():
    db = MagicMock()
    before = datetime.now(timezone.utc)

    ticket = create_ticket(db, uuid.uuid4(), "s", "b", "not-a-real-priority")

    expected = before + timedelta(hours=SLA_HOURS_BY_PRIORITY["medium"])
    assert abs((ticket.sla_due_at - expected).total_seconds()) < 5


def test_add_message_raises_for_unknown_ticket():
    db = MagicMock()
    db.get.return_value = None
    with pytest.raises(TicketNotFoundError):
        add_message(db, uuid.uuid4(), uuid.uuid4(), "student", "hello")


def test_add_message_reopens_a_closed_ticket_when_student_replies():
    ticket = SimpleNamespace(id=uuid.uuid4(), status="closed", resolved_at=datetime.now(timezone.utc))
    db = MagicMock()
    db.get.return_value = ticket

    add_message(db, ticket.id, uuid.uuid4(), "student", "still broken")

    assert ticket.status == "open"
    assert ticket.resolved_at is None


def test_add_message_admin_reply_never_reopens_a_resolved_ticket():
    ticket = SimpleNamespace(id=uuid.uuid4(), status="resolved", resolved_at=datetime.now(timezone.utc))
    db = MagicMock()
    db.get.return_value = ticket

    add_message(db, ticket.id, uuid.uuid4(), "admin", "closing this out")

    assert ticket.status == "resolved"  # unchanged — only a STUDENT reply reopens


def test_update_ticket_sets_resolved_at_on_resolve():
    ticket = SimpleNamespace(id=uuid.uuid4(), status="open", priority="medium", assigned_to=None, resolved_at=None)
    db = MagicMock()
    db.get.return_value = ticket

    update_ticket(db, ticket.id, status="resolved", priority=None, assigned_to=None)

    assert ticket.status == "resolved"
    assert ticket.resolved_at is not None


def test_update_ticket_clears_resolved_at_when_moved_back_to_open():
    ticket = SimpleNamespace(
        id=uuid.uuid4(), status="resolved", priority="medium", assigned_to=None,
        resolved_at=datetime.now(timezone.utc),
    )
    db = MagicMock()
    db.get.return_value = ticket

    update_ticket(db, ticket.id, status="open", priority=None, assigned_to=None)

    assert ticket.resolved_at is None


def test_update_ticket_raises_for_unknown_ticket():
    db = MagicMock()
    db.get.return_value = None
    with pytest.raises(TicketNotFoundError):
        update_ticket(db, uuid.uuid4(), status="resolved", priority=None, assigned_to=None)
