"""Add phone verification fields to profiles (MSG91 OTP), plus an
append-only phone_verification_attempts ledger for rate-limiting.

phone_verified defaults false. A partial unique index enforces that no
two profiles can hold the same *verified* phone number, while
unverified/null phones stay unrestricted so a student can retry a
typo'd number freely. phone_verification_attempts is insert-only —
queried by profile_id + created_at to enforce a resend/attempt window,
never edited or deleted, matching this project's other audit-ledger
tables.

Revision ID: 0018
Revises: 0017
Create Date: 2026-08-23

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0018"
down_revision: Union[str, None] = "0017"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("profiles", sa.Column("phone", sa.String(length=20), nullable=True))
    op.add_column(
        "profiles",
        sa.Column("phone_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column("profiles", sa.Column("phone_verified_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index(
        "ix_profiles_phone_verified_unique",
        "profiles",
        ["phone"],
        unique=True,
        postgresql_where=sa.text("phone_verified = true"),
    )

    op.create_table(
        "phone_verification_attempts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "profile_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("phone", sa.String(length=20), nullable=False),
        sa.Column("success", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index(
        "ix_phone_verification_attempts_profile_id", "phone_verification_attempts", ["profile_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_phone_verification_attempts_profile_id", table_name="phone_verification_attempts")
    op.drop_table("phone_verification_attempts")
    op.drop_index("ix_profiles_phone_verified_unique", table_name="profiles")
    op.drop_column("profiles", "phone_verified_at")
    op.drop_column("profiles", "phone_verified")
    op.drop_column("profiles", "phone")
