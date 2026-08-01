"""Question confidence breakdown (extraction/classification/validation) +
validation_jobs table for the new AI validation stage.

Revision ID: 0005
Revises: 0004
Create Date: 2026-08-01

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: Union[str, None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("questions", sa.Column("extraction_confidence", sa.Float(), nullable=True))
    op.add_column("questions", sa.Column("classification_confidence", sa.Float(), nullable=True))
    op.add_column("questions", sa.Column("validation_confidence", sa.Float(), nullable=True))

    # confidence_score IS the extraction confidence for every row that
    # exists today (classification/validation didn't exist yet when they
    # were extracted) — backfill directly, no new computation needed.
    op.execute("UPDATE questions SET extraction_confidence = confidence_score")

    # The baseline was classified for real before this migration; recover
    # classification_confidence from what's already sitting in metadata
    # rather than leaving it null until a reclassification run.
    op.execute(
        "UPDATE questions SET classification_confidence = "
        "(metadata->'classification'->>'model_confidence')::float "
        "WHERE metadata->'classification'->>'model_confidence' IS NOT NULL"
    )

    op.create_table(
        "validation_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("celery_task_id", sa.String(), nullable=True),
        sa.Column(
            "status",
            sa.Enum("queued", "running", "succeeded", "failed", name="validation_job_status"),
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
    op.create_index("ix_validation_jobs_status", "validation_jobs", ["status"])
    op.create_index("ix_validation_jobs_upload_id", "validation_jobs", ["upload_id"])


def downgrade() -> None:
    op.drop_index("ix_validation_jobs_upload_id", table_name="validation_jobs")
    op.drop_index("ix_validation_jobs_status", table_name="validation_jobs")
    op.drop_table("validation_jobs")

    bind = op.get_bind()
    sa.Enum(name="validation_job_status").drop(bind, checkfirst=True)

    op.drop_column("questions", "validation_confidence")
    op.drop_column("questions", "classification_confidence")
    op.drop_column("questions", "extraction_confidence")
