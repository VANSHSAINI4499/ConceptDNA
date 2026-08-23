"""Independent answer-key verification (solver + deterministic + AI
verifier — app/ai_pipeline/verification_service.py). See Memory.md for the
architecture this closes: the existing answer-key stage's structured
correct_option_order_index was never cross-checked against its own paired
reasoning text, and the integrity checker that was supposed to catch that
is text-pattern-matching only (68% of the real bank landed in an invisible
UNCLEAR bucket).

Adds a new, explicit verification_status column to `questions` — separate
from `status` (Admin content approval) on purpose: a question needs BOTH an
Admin signoff AND an independent correctness signoff, and "not flagged"
must never silently mean "verified" again. Every existing approved question
backfills to 'unverified' by the column default, but this migration does
NOT change any query that decides student eligibility — see Memory.md/the
architecture plan for why enforcement for the existing 1,811 questions is a
deliberately separate, later, human-approved step.

Also adds 'solver'/'verifier' to ai_usage_stage so the two new AI call
types get the same cost/usage tracking every existing stage already has.

Revision ID: 0019
Revises: 0018
Create Date: 2026-08-23

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0019"
down_revision: Union[str, None] = "0018"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    # Postgres ENUM types aren't auto-created by add_column the way
    # create_table does it — must create the type explicitly first (same
    # fix migration 0014 needed for theme_preference/font_size_preference).
    verification_status_enum = sa.Enum(
        "unverified", "verifying", "verified", "needs_review", "failed",
        name="verification_status",
    )
    verification_status_enum.create(bind, checkfirst=True)

    op.add_column(
        "questions",
        sa.Column("verification_status", verification_status_enum, nullable=False, server_default="unverified"),
    )
    op.add_column("questions", sa.Column("verification_confidence", sa.Float(), nullable=True))
    op.add_column("questions", sa.Column("verification_version", sa.String(), nullable=True))
    op.add_column(
        "questions", sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_index("ix_questions_verification_status", "questions", ["verification_status"])

    op.create_table(
        "verification_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("celery_task_id", sa.String(), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "queued", "running", "paused", "succeeded", "failed", "cancelled",
                name="verification_job_status",
            ),
            nullable=False,
            server_default="queued",
        ),
        sa.Column("upload_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("questions_total", sa.Integer(), nullable=True),
        sa.Column("questions_done", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("questions_retried", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "failed_questions", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"
        ),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_progress_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["upload_id"], ["uploads.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_verification_jobs_status", "verification_jobs", ["status"])
    op.create_index("ix_verification_jobs_upload_id", "verification_jobs", ["upload_id"])

    # ALTER TYPE ... ADD VALUE cannot run inside the migration's normal
    # transaction — same autocommit_block() technique migrations 0009/0012 used.
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE ai_usage_stage ADD VALUE IF NOT EXISTS 'solver'")
        op.execute("ALTER TYPE ai_usage_stage ADD VALUE IF NOT EXISTS 'verifier'")


def downgrade() -> None:
    op.drop_index("ix_verification_jobs_upload_id", table_name="verification_jobs")
    op.drop_index("ix_verification_jobs_status", table_name="verification_jobs")
    op.drop_table("verification_jobs")

    bind = op.get_bind()
    sa.Enum(name="verification_job_status").drop(bind, checkfirst=True)

    op.drop_index("ix_questions_verification_status", table_name="questions")
    op.drop_column("questions", "verified_at")
    op.drop_column("questions", "verification_version")
    op.drop_column("questions", "verification_confidence")
    op.drop_column("questions", "verification_status")
    sa.Enum(name="verification_status").drop(bind, checkfirst=True)

    # Postgres has no DROP VALUE for enums — same pragmatic tradeoff as
    # migration 0006/0009/0012's downgrades: removing 'solver'/'verifier'
    # from ai_usage_stage would require rebuilding the type for no real benefit.
