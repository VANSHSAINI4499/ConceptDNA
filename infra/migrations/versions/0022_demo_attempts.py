"""Adds demo_attempts: a single flat table backing the public /demo test's
mandatory name capture (Phase 2 per Phase-Prompts.md).

Deliberately has no foreign keys to profiles/tests/questions — /demo is
intentionally unauthenticated and its 20 questions are a static frontend
bundle (apps/web/src/data/demoQuestions.ts), not rows in the real question
bank, so there's nothing relational to attach this to (see
app/demo/models.py). Purely additive: no existing table is touched.

RLS is enabled immediately on creation, matching migration 0021's fix for
every other public table — this one is only ever written/read through
FastAPI's own DATABASE_URL connection (the table owner, which RLS doesn't
restrict), never through Supabase's PostgREST/anon-key path. No policies
added, same reasoning as 0021.

Revision ID: 0022
Revises: 0021
Create Date: 2026-08-25

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0022"
down_revision: Union[str, None] = "0021"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "demo_attempts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column(
            "status",
            sa.Enum("in_progress", "submitted", name="demo_attempt_status"),
            nullable=False,
            server_default="in_progress",
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("total_questions", sa.Integer(), nullable=True),
        sa.Column("correct_count", sa.Integer(), nullable=True),
        sa.Column("wrong_count", sa.Integer(), nullable=True),
        sa.Column("unattempted_count", sa.Integer(), nullable=True),
        sa.Column("score", sa.Numeric(), nullable=True),
        sa.Column("accuracy_percentage", sa.Numeric(), nullable=True),
        sa.Column("subject_breakdown", postgresql.JSONB(), nullable=True),
    )
    op.execute('ALTER TABLE "demo_attempts" ENABLE ROW LEVEL SECURITY')


def downgrade() -> None:
    op.drop_table("demo_attempts")
    sa.Enum(name="demo_attempt_status").drop(op.get_bind(), checkfirst=True)
