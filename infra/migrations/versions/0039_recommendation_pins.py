"""Recommendation pins (ADMIN_PANEL_BUILD.md Phase 10): an admin's manual
annotation on top of the real, live-computed Recovery Engine output
(app/recovery_engine/service.py) for one student — never a substitution
of that engine's own algorithm, which stays completely untouched. Purely
additive.

Revision ID: 0039
Revises: 0038
Create Date: 2026-09-05

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0039"
down_revision: Union[str, None] = "0038"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "recommendation_pins",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("student_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("subject", sa.String(), nullable=False),
        sa.Column("topic", sa.String(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("pinned_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("profiles.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_recommendation_pins_student_id", "recommendation_pins", ["student_id"])


def downgrade() -> None:
    op.drop_index("ix_recommendation_pins_student_id", table_name="recommendation_pins")
    op.drop_table("recommendation_pins")
