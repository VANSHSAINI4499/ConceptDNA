"""Question-paper ingestion job tracking (new pdf_ingest pipeline's admin
endpoint — QUESTION-BANK-PIPELINE-PLAN.md §4/§7 Phase 10.5). Same shape as
every other job table (ExtractionJob/ClassificationJob/AnswerKeyJob/
ValidationJob/UnifiedAIJob/VerificationJob) — one dedicated job table per
stage, never a content table doing double duty as its own job tracker.
`test_papers.ingestion_status` (migration 0028) stays the coarse mirror,
updated in lockstep by the Celery task — same Upload.status/ExtractionJob.status
relationship the old pipeline already has.

Additive only — no existing table/column/row touched.

Revision ID: 0029
Revises: 0028
Create Date: 2026-09-04

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0029"
down_revision: Union[str, None] = "0028"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "question_paper_ingestion_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("celery_task_id", sa.String(), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "queued", "running", "paused", "succeeded", "failed", "cancelled",
                name="question_paper_ingestion_job_status",
            ),
            nullable=False,
            server_default="queued",
        ),
        sa.Column("test_paper_id", postgresql.UUID(as_uuid=True), nullable=False),
        # The exact build_report() output once the job finishes (plan §3/§4
        # shape) — null until then.
        sa.Column("report", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["test_paper_id"], ["test_papers.id"], ondelete="CASCADE"),
    )
    op.create_index(
        "ix_question_paper_ingestion_jobs_status", "question_paper_ingestion_jobs", ["status"]
    )
    op.create_index(
        "ix_question_paper_ingestion_jobs_test_paper_id", "question_paper_ingestion_jobs", ["test_paper_id"]
    )
    op.execute('ALTER TABLE "question_paper_ingestion_jobs" ENABLE ROW LEVEL SECURITY')


def downgrade() -> None:
    op.execute('ALTER TABLE "question_paper_ingestion_jobs" DISABLE ROW LEVEL SECURITY')
    op.drop_index("ix_question_paper_ingestion_jobs_test_paper_id", table_name="question_paper_ingestion_jobs")
    op.drop_index("ix_question_paper_ingestion_jobs_status", table_name="question_paper_ingestion_jobs")
    op.drop_table("question_paper_ingestion_jobs")
    bind = op.get_bind()
    sa.Enum(name="question_paper_ingestion_job_status").drop(bind, checkfirst=True)
