"""unified_ai_jobs table for the new Unified AI Processing stage (merges
classification + answer-key + validation into one call per question), plus
'unified' added to the ai_usage_stage enum so its usage/cost gets tracked
alongside the other four stages.

Additive only: no changes to questions/options, and the three legacy job
tables (classification_jobs/answer_key_jobs/validation_jobs) are untouched
and remain fully functional — this stage runs alongside them during the
verification window, not in place of them yet.

Revision ID: 0012
Revises: 0011
Create Date: 2026-08-04

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0012"
down_revision: Union[str, None] = "0011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "unified_ai_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("celery_task_id", sa.String(), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "queued", "running", "paused", "succeeded", "failed", "cancelled",
                name="unified_ai_job_status",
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
    op.create_index("ix_unified_ai_jobs_status", "unified_ai_jobs", ["status"])
    op.create_index("ix_unified_ai_jobs_upload_id", "unified_ai_jobs", ["upload_id"])

    # ALTER TYPE ... ADD VALUE cannot run inside the migration's normal
    # transaction — same autocommit_block() technique migration 0009 used.
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE ai_usage_stage ADD VALUE IF NOT EXISTS 'unified'")


def downgrade() -> None:
    op.drop_index("ix_unified_ai_jobs_upload_id", table_name="unified_ai_jobs")
    op.drop_index("ix_unified_ai_jobs_status", table_name="unified_ai_jobs")
    op.drop_table("unified_ai_jobs")

    bind = op.get_bind()
    sa.Enum(name="unified_ai_job_status").drop(bind, checkfirst=True)

    # Postgres has no DROP VALUE for enums — same pragmatic tradeoff as
    # migration 0006/0009's downgrades: removing 'unified' from
    # ai_usage_stage would require rebuilding the type for no real benefit.
