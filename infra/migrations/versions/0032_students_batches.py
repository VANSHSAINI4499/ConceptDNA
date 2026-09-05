"""Add batches, and two additive columns on profiles: is_active and
batch_id (ADMIN_PANEL_BUILD.md Phase 4). Purely additive.

`profiles.is_active` is a general account-disable gate — used for Students
here and reused as-is for Admin Users in Phase 12, rather than inventing a
second flag later. Enforced in app/core/security.py's get_current_profile,
so a deactivated account (student or admin) is rejected on its very next
authenticated request, not just hidden in the UI.

`profiles.batch_id` is nullable/SET NULL: a student not yet assigned to a
batch, or a batch that's later deactivated, must never block a student's
own account.

Revision ID: 0032
Revises: 0031
Create Date: 2026-09-05

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0032"
down_revision: Union[str, None] = "0031"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_ACADEMIC_STANDARD = postgresql.ENUM("11th", "12th", "dropper", name="academic_standard", create_type=False)


def upgrade() -> None:
    op.create_table(
        "batches",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("standard", _ACADEMIC_STANDARD, nullable=True),
        sa.Column("code", sa.String(length=30), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("code", name="uq_batches_code"),
    )

    op.add_column("profiles", sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"))
    op.add_column(
        "profiles",
        sa.Column("batch_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("batches.id", ondelete="SET NULL"), nullable=True),
    )
    op.create_index("ix_profiles_batch_id", "profiles", ["batch_id"])


def downgrade() -> None:
    op.drop_index("ix_profiles_batch_id", table_name="profiles")
    op.drop_column("profiles", "batch_id")
    op.drop_column("profiles", "is_active")
    op.drop_table("batches")
