"""Phase 2 ingestion: uploads, extraction_jobs, question provenance columns.

Revision ID: 0002
Revises: 0001
Create Date: 2026-07-23

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "uploads",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("filename", sa.String(), nullable=False),
        sa.Column("r2_key", sa.String(), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("uploaded_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "status",
            sa.Enum("uploaded", "processing", "extracted", "failed", name="upload_status"),
            nullable=False,
            server_default="uploaded",
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            onupdate=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["uploaded_by"], ["profiles.id"], ondelete="RESTRICT"),
    )

    op.create_table(
        "extraction_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("upload_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("celery_task_id", sa.String(), nullable=True),
        sa.Column(
            "status",
            sa.Enum("queued", "running", "succeeded", "failed", name="job_status"),
            nullable=False,
            server_default="queued",
        ),
        sa.Column("pages_total", sa.Integer(), nullable=True),
        sa.Column("pages_done", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("questions_extracted", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["upload_id"], ["uploads.id"], ondelete="CASCADE"),
    )

    op.add_column("questions", sa.Column("upload_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("questions", sa.Column("source_page_number", sa.Integer(), nullable=True))
    op.add_column("questions", sa.Column("source_question_number", sa.Integer(), nullable=True))
    op.add_column("questions", sa.Column("extraction_model", sa.String(), nullable=True))
    op.create_foreign_key(
        "fk_questions_upload_id", "questions", "uploads", ["upload_id"], ["id"], ondelete="SET NULL"
    )

    op.create_index("ix_uploads_status", "uploads", ["status"])
    op.create_index("ix_extraction_jobs_upload_id", "extraction_jobs", ["upload_id"])
    op.create_index("ix_extraction_jobs_status", "extraction_jobs", ["status"])
    op.create_index("ix_questions_upload_id", "questions", ["upload_id"])
    # The review queue is "pending questions, lowest confidence first" —
    # see Architecture.md's confidence-gated queue.
    op.create_index("ix_questions_status_confidence", "questions", ["status", "confidence_score"])


def downgrade() -> None:
    op.drop_index("ix_questions_status_confidence", table_name="questions")
    op.drop_index("ix_questions_upload_id", table_name="questions")
    op.drop_index("ix_extraction_jobs_status", table_name="extraction_jobs")
    op.drop_index("ix_extraction_jobs_upload_id", table_name="extraction_jobs")
    op.drop_index("ix_uploads_status", table_name="uploads")

    op.drop_constraint("fk_questions_upload_id", "questions", type_="foreignkey")
    op.drop_column("questions", "extraction_model")
    op.drop_column("questions", "source_question_number")
    op.drop_column("questions", "source_page_number")
    op.drop_column("questions", "upload_id")

    op.drop_table("extraction_jobs")
    op.drop_table("uploads")

    bind = op.get_bind()
    for enum_name in ("job_status", "upload_status"):
        sa.Enum(name=enum_name).drop(bind, checkfirst=True)
