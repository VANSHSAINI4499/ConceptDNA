"""LOCAL_EXTRACTION_PIPELINE.md Phase 14 (revised per explicit user
direction — see docs/EXTRACTION_BUILD_LOG.md) — both the local and Gemini
document-extraction engines stay. Selection becomes a real, per-job choice
stored on the job itself, not decided only by the global
DOCUMENT_EXTRACTION_ENGINE setting (which remains the *default* used when
an admin doesn't explicitly pick one at upload time).

Revision ID: 0048
Revises: 0047
Create Date: 2026-09-06

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0048"
down_revision: Union[str, None] = "0047"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

QUESTION_PAPER_EXTRACTION_ENGINES = ("local", "gemini")


def upgrade() -> None:
    engine_enum = sa.Enum(*QUESTION_PAPER_EXTRACTION_ENGINES, name="question_paper_extraction_engine")
    engine_enum.create(op.get_bind())
    op.add_column(
        "question_paper_ingestion_jobs",
        sa.Column("extraction_engine", engine_enum, nullable=False, server_default="local"),
    )


def downgrade() -> None:
    op.drop_column("question_paper_ingestion_jobs", "extraction_engine")
    sa.Enum(name="question_paper_extraction_engine").drop(op.get_bind())
