"""Recompute confidence_score as overall = LEAST(extraction, classification)
for rows already classified before 0005's confidence-breakdown columns
existed — 0005 backfilled the sub-scores but left confidence_score itself
unchanged; this finishes making it a real composite for existing data.

Revision ID: 0006
Revises: 0005
Create Date: 2026-08-01

"""

from typing import Sequence, Union

from alembic import op

revision: str = "0006"
down_revision: Union[str, None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "UPDATE questions SET confidence_score = LEAST(extraction_confidence, classification_confidence) "
        "WHERE classification_confidence IS NOT NULL"
    )


def downgrade() -> None:
    # Data-only correction — reversing would mean restoring extraction-only
    # confidence_score for classified rows, which isn't recoverable from the
    # current schema alone (extraction_confidence already holds that value,
    # so nothing is actually lost; no destructive action to undo here).
    pass
