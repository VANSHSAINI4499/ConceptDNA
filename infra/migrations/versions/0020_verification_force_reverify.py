"""Adds force_reverify + question_ids to verification_jobs, so an explicit
re-verification of already-verified questions (e.g. after a solver/verifier
prompt or config change bumps VERIFICATION_ENGINE_VERSION) is a distinct,
deliberate operation — never an accidental side effect of a normal audit
rerun. See app/ai_pipeline/verification_service.py's select_unverified:
force_reverify=True REQUIRES question_ids (never an unscoped mass
reverify), enforced in code, not just documented here.

Additive only — no existing questions/options/verification_jobs data
touched.

Revision ID: 0020
Revises: 0019
Create Date: 2026-08-23

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0020"
down_revision: Union[str, None] = "0019"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "verification_jobs",
        sa.Column("force_reverify", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "verification_jobs",
        sa.Column(
            "question_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=True
        ),
    )


def downgrade() -> None:
    op.drop_column("verification_jobs", "question_ids")
    op.drop_column("verification_jobs", "force_reverify")
