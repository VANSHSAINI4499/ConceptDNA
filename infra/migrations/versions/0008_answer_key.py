"""Question.answer_key_confidence + answer_key_jobs table for the new AI
answer-key-generation stage.

Revision ID: 0008
Revises: 0007
Create Date: 2026-08-01

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008"
down_revision: Union[str, None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("questions", sa.Column("answer_key_confidence", sa.Float(), nullable=True))

    op.create_table(
        "answer_key_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("celery_task_id", sa.String(), nullable=True),
        sa.Column(
            "status",
            sa.Enum("queued", "running", "succeeded", "failed", name="answer_key_job_status"),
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
        sa.ForeignKeyConstraint(["upload_id"], ["uploads.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_answer_key_jobs_status", "answer_key_jobs", ["status"])
    op.create_index("ix_answer_key_jobs_upload_id", "answer_key_jobs", ["upload_id"])


def downgrade() -> None:
    op.drop_index("ix_answer_key_jobs_upload_id", table_name="answer_key_jobs")
    op.drop_index("ix_answer_key_jobs_status", table_name="answer_key_jobs")
    op.drop_table("answer_key_jobs")

    bind = op.get_bind()
    sa.Enum(name="answer_key_job_status").drop(bind, checkfirst=True)

    op.drop_column("questions", "answer_key_confidence")
