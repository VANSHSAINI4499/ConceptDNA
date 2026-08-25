"""Phase 8 — individual test performance report (Phase-Prompts.md).

Adds `attempts.report`: the persisted per-attempt performance snapshot
(total/correct/wrong/unattempted, score, accuracy, time taken,
question-wise/subject-wise/difficulty-wise breakdown), generated once by
finalize_attempt (app/tests/service.py) at submit time and never
overwritten. One nullable JSONB column — null for any attempt still
in_progress, and for an attempt submitted before this column existed.

Purely additive — no existing column touched, no existing row altered.

Revision ID: 0025
Revises: 0024
Create Date: 2026-08-25

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0025"
down_revision: Union[str, None] = "0024"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("attempts", sa.Column("report", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("attempts", "report")
