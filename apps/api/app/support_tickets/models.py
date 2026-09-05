import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

TICKET_STATUSES = ("open", "in_progress", "resolved", "closed")
TICKET_PRIORITIES = ("low", "medium", "high", "urgent")
MESSAGE_SENDER_ROLES = ("student", "admin")


class SupportTicket(Base):
    """A student-raised support ticket (ADMIN_PANEL_BUILD.md Phase 11).
    Never hard-deleted — `status` moves open -> in_progress -> resolved ->
    closed, and a closed ticket can be reopened by a new student reply
    (see app/support_tickets/service.py's add_message)."""

    __tablename__ = "support_tickets"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    subject: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(Enum(*TICKET_STATUSES, name="support_ticket_status"), nullable=False, default="open")
    priority: Mapped[str] = mapped_column(Enum(*TICKET_PRIORITIES, name="support_ticket_priority"), nullable=False, default="medium")
    assigned_to: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True
    )
    # A simple, fixed SLA clock (Phase 11's own scope — no per-priority
    # configurable SLA policy yet): set once at creation, never recomputed.
    sla_due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class SupportTicketMessage(Base):
    """One message in a ticket's thread — student and admin replies share
    this same table/timeline, ordered by created_at, so the thread reads
    as one real conversation."""

    __tablename__ = "support_ticket_messages"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    ticket_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("support_tickets.id", ondelete="CASCADE"), nullable=False
    )
    sender_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="RESTRICT"), nullable=False
    )
    sender_role: Mapped[str] = mapped_column(Enum(*MESSAGE_SENDER_ROLES, name="support_ticket_sender_role"), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
