"""Add parental-consent verification fields to consent_records:
parent_email, token_hash, token_expires_at, verified_at.

Turns the consent_records stub (status=pending only, no verification
mechanism — see the ConsentRecord model docstring) into a real,
token-based email-link verification flow. token_hash stores a SHA-256
hash of the emailed token, never the raw token, so a DB read alone
can't be used to forge a verification. Additive-only, no backfill —
existing pending rows just have all four new columns null until an
Admin generates a link for them.

Revision ID: 0015
Revises: 0014
Create Date: 2026-08-19

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0015"
down_revision: Union[str, None] = "0014"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("consent_records", sa.Column("parent_email", sa.String(), nullable=True))
    op.add_column("consent_records", sa.Column("token_hash", sa.String(), nullable=True))
    op.add_column("consent_records", sa.Column("token_expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("consent_records", sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_consent_records_token_hash", "consent_records", ["token_hash"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_consent_records_token_hash", table_name="consent_records")
    op.drop_column("consent_records", "verified_at")
    op.drop_column("consent_records", "token_expires_at")
    op.drop_column("consent_records", "token_hash")
    op.drop_column("consent_records", "parent_email")
