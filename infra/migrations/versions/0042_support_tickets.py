"""Support Tickets (ADMIN_PANEL_BUILD.md Phase 11): student-raised
tickets with an admin reply thread, assignment, status, and a fixed SLA
clock. Purely additive.

Revision ID: 0042
Revises: 0041
Create Date: 2026-09-05

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0042"
down_revision: Union[str, None] = "0041"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_STATUS = postgresql.ENUM("open", "in_progress", "resolved", "closed", name="support_ticket_status")
_PRIORITY = postgresql.ENUM("low", "medium", "high", "urgent", name="support_ticket_priority")
_SENDER_ROLE = postgresql.ENUM("student", "admin", name="support_ticket_sender_role")


def upgrade() -> None:
    op.create_table(
        "support_tickets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("student_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("subject", sa.String(), nullable=False),
        sa.Column("status", _STATUS, nullable=False, server_default="open"),
        sa.Column("priority", _PRIORITY, nullable=False, server_default="medium"),
        sa.Column("assigned_to", postgresql.UUID(as_uuid=True), sa.ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True),
        sa.Column("sla_due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_support_tickets_student_id", "support_tickets", ["student_id"])

    op.create_table(
        "support_ticket_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("ticket_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("support_tickets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sender_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("profiles.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("sender_role", _SENDER_ROLE, nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_support_ticket_messages_ticket_id", "support_ticket_messages", ["ticket_id"])


def downgrade() -> None:
    op.drop_index("ix_support_ticket_messages_ticket_id", table_name="support_ticket_messages")
    op.drop_table("support_ticket_messages")
    op.drop_index("ix_support_tickets_student_id", table_name="support_tickets")
    op.drop_table("support_tickets")
    _SENDER_ROLE.drop(op.get_bind(), checkfirst=True)
    _PRIORITY.drop(op.get_bind(), checkfirst=True)
    _STATUS.drop(op.get_bind(), checkfirst=True)
