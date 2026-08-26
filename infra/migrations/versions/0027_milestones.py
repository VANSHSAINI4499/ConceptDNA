"""Add milestone support (Phase 4, phases_of_question.md):

1. A new `test_type` enum value, "milestone" — Official Milestone Tests
   are explicitly a separate concept from diagnostic/practice/mock (see
   the phase's own "do not conflate" instruction), not a flag on `mock`.
   Postgres allows ADD VALUE inside a transaction as long as the new
   value isn't used in the same transaction — this migration only adds
   it, nothing here inserts a row using it.

2. `milestone_configs` — the milestone metadata/configuration Phase 1's
   audit confirmed doesn't exist at all yet (sequence, name, question
   count, pass threshold). Per-student unlock/clear state is deliberately
   NOT a separate stored table: it's computed fresh from real
   Test/Attempt rows every time (app/milestones/service.py), the same
   "derive it, don't cache a separate copy that can drift" pattern
   TestProgressionItem/compute_student_analytics already use.

Purely additive — no existing table/column altered.

Revision ID: 0027
Revises: 0026
Create Date: 2026-08-28

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0027"
down_revision: Union[str, None] = "0026"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TYPE test_type ADD VALUE IF NOT EXISTS 'milestone'")

    op.create_table(
        "milestone_configs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("sequence_order", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        # 180 questions / 720 total marks matches real NEET format
        # (DEFAULT_MARKING_SCHEME's +4 correct) — see app/tests/service.py.
        sa.Column("question_count", sa.Integer(), nullable=False, server_default="180"),
        sa.Column("pass_threshold", sa.Integer(), nullable=False, server_default="500"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("sequence_order", name="uq_milestone_configs_sequence_order"),
    )


def downgrade() -> None:
    op.drop_table("milestone_configs")
    # Postgres has no ALTER TYPE ... DROP VALUE — removing an enum value
    # cleanly requires rebuilding the type, which risks any row already
    # using it. Left as-is on downgrade, same trade-off this project
    # already accepts for its other native enums.
