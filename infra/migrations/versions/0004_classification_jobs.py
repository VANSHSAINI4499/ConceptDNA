"""classification_jobs: progress tracking for the concurrent classification pipeline.

Revision ID: 0004
Revises: 0003
Create Date: 2026-07-31

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "classification_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("celery_task_id", sa.String(), nullable=True),
        sa.Column(
            "status",
            sa.Enum("queued", "running", "succeeded", "failed", name="classification_job_status"),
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
    op.create_index("ix_classification_jobs_status", "classification_jobs", ["status"])
    op.create_index("ix_classification_jobs_upload_id", "classification_jobs", ["upload_id"])


def downgrade() -> None:
    op.drop_index("ix_classification_jobs_upload_id", table_name="classification_jobs")
    op.drop_index("ix_classification_jobs_status", table_name="classification_jobs")
    op.drop_table("classification_jobs")

    bind = op.get_bind()
    sa.Enum(name="classification_job_status").drop(bind, checkfirst=True)
