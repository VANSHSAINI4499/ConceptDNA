"""LOCAL_EXTRACTION_PIPELINE.md Phase 12 (retry) — a real retry endpoint for
a failed/partial QuestionPaperIngestionJob needs the original question/
solution filenames to re-stage the (never-deleted, see
app/admin/router.py's staging_key usage) PDF bytes under a new job id and
re-dispatch. Neither filename was previously persisted anywhere on the job
or its TestPaper (only passed transiently to the Celery task at creation
time) — genuinely missing fields, not a duplicate of anything existing.

Revision ID: 0047
Revises: 0046
Create Date: 2026-09-06

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0047"
down_revision: Union[str, None] = "0046"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("question_paper_ingestion_jobs", sa.Column("question_filename", sa.String(), nullable=True))
    op.add_column("question_paper_ingestion_jobs", sa.Column("solution_filename", sa.String(), nullable=True))
    op.add_column(
        "question_paper_ingestion_jobs",
        sa.Column("retried_from_job_id", sa.UUID(as_uuid=True), sa.ForeignKey("question_paper_ingestion_jobs.id"), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("question_paper_ingestion_jobs", "retried_from_job_id")
    op.drop_column("question_paper_ingestion_jobs", "solution_filename")
    op.drop_column("question_paper_ingestion_jobs", "question_filename")
