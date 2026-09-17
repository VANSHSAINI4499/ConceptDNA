"""Phase 1 of the structured-question-content initiative (see Phase 0's
audit: ~430 of 2,678 questions are match_following/assertion_reason/
statement_pair/image_dependent content currently flattened into stem_text
as prose, because question_type is hardcoded to single_correct everywhere
it's written today).

Purely additive: one new nullable JSONB column. NULL for every existing
row — no backfill happens here, no existing column is touched, and nothing
in the application reads or writes this column yet (Phase 2 wires both live
extraction engines to populate it for new ingestions; Phase 3 backfills the
existing rows). Safe to run against production with zero risk to existing
student/test/payment data; fully reversible by dropping the column.

Revision ID: 0049
Revises: 0048
Create Date: 2026-09-17

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "0049"
down_revision: Union[str, None] = "0048"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "questions",
        sa.Column("structured_content", JSONB, nullable=True),
    )


def downgrade() -> None:
    op.drop_column("questions", "structured_content")
