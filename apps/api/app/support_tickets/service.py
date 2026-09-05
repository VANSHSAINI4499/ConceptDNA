import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.support_tickets.models import SupportTicket, SupportTicketMessage

SLA_HOURS_BY_PRIORITY = {"urgent": 4, "high": 24, "medium": 48, "low": 72}


class TicketNotFoundError(Exception):
    pass


def create_ticket(db: Session, student_id: uuid.UUID, subject: str, body: str, priority: str) -> SupportTicket:
    now = datetime.now(timezone.utc)
    ticket = SupportTicket(
        student_id=student_id, subject=subject, priority=priority,
        sla_due_at=now + timedelta(hours=SLA_HOURS_BY_PRIORITY.get(priority, 48)),
    )
    db.add(ticket)
    db.flush()
    db.add(SupportTicketMessage(ticket_id=ticket.id, sender_id=student_id, sender_role="student", body=body))
    db.commit()
    db.refresh(ticket)
    return ticket


def add_message(db: Session, ticket_id: uuid.UUID, sender_id: uuid.UUID, sender_role: str, body: str) -> SupportTicketMessage:
    ticket = db.get(SupportTicket, ticket_id)
    if ticket is None:
        raise TicketNotFoundError("No such ticket.")
    message = SupportTicketMessage(ticket_id=ticket_id, sender_id=sender_id, sender_role=sender_role, body=body)
    db.add(message)
    # A student replying to a closed/resolved ticket reopens it — a real
    # conversation continuing, never a dead end the student can't escalate.
    if sender_role == "student" and ticket.status in ("resolved", "closed"):
        ticket.status = "open"
        ticket.resolved_at = None
    db.commit()
    db.refresh(message)
    return message


def update_ticket(
    db: Session, ticket_id: uuid.UUID, *, status: str | None, priority: str | None, assigned_to: uuid.UUID | None,
) -> SupportTicket:
    ticket = db.get(SupportTicket, ticket_id)
    if ticket is None:
        raise TicketNotFoundError("No such ticket.")
    if status is not None:
        ticket.status = status
        ticket.resolved_at = datetime.now(timezone.utc) if status == "resolved" else None
    if priority is not None:
        ticket.priority = priority
    if assigned_to is not None:
        ticket.assigned_to = assigned_to
    db.commit()
    db.refresh(ticket)
    return ticket
