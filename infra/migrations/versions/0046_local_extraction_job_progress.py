"""LOCAL_EXTRACTION_PIPELINE.md Phase 10 — the local pipeline's per-page
processing can genuinely partially succeed (some pages OCR cleanly, one
page fails) in a way the existing question_paper_ingestion_job_status enum
(queued/running/paused/succeeded/failed/cancelled) can't represent — a
"succeeded" run that silently ate a real per-page failure, or a "failed"
run that throws away real, usable extracted pages, are both misleading.
Adds 'partial' (same additive-enum-value technique as migration 0009) plus
two progress columns so a client can show real progress instead of a flat
"running" for a multi-page paper.

Revision ID: 0046
Revises: 0045
Create Date: 2026-09-06

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0046"
down_revision: Union[str, None] = "0045"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE question_paper_ingestion_job_status ADD VALUE IF NOT EXISTS 'partial'")

    op.add_column("question_paper_ingestion_jobs", sa.Column("pages_done", sa.Integer(), nullable=True))
    op.add_column("question_paper_ingestion_jobs", sa.Column("page_count", sa.Integer(), nullable=True))
    op.add_column("question_paper_ingestion_jobs", sa.Column("current_stage", sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column("question_paper_ingestion_jobs", "current_stage")
    op.drop_column("question_paper_ingestion_jobs", "page_count")
    op.drop_column("question_paper_ingestion_jobs", "pages_done")
    # Postgres has no DROP VALUE for enums — 'partial' stays defined on
    # downgrade, matching migration 0009's own precedent for 'paused'/
    # 'cancelled'.
