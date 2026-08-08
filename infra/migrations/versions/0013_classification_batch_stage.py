"""Add 'classification_batch' to the ai_usage_stage enum, for the new
batched-classification path (behind settings.classification_batch_size,
default 1/off) — keeps its usage/cost cleanly distinguishable from the
unbatched 'classification' stage for the required before/after benchmark.

No table changes — same additive-only shape as migration 0012's 'unified'
enum addition.

Revision ID: 0013
Revises: 0012
Create Date: 2026-08-04

"""

from typing import Sequence, Union

from alembic import op

revision: str = "0013"
down_revision: Union[str, None] = "0012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE ai_usage_stage ADD VALUE IF NOT EXISTS 'classification_batch'")


def downgrade() -> None:
    # Postgres has no DROP VALUE for enums — same pragmatic tradeoff as
    # migrations 0006/0009/0012's downgrades.
    pass
