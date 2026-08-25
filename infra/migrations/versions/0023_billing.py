"""Phase 3 — payment & student activation (Phase-Prompts.md).

Adds `plans` (server-authoritative pricing — needed even before Phase 5
formalizes pricing management, because the backend can't validate a
Razorpay order amount against a price the client sent) and `payments` (one
row per payment attempt, an append-mostly ledger — same convention as
phone_verification_attempts). Extends `profiles` with the fields
require_active_plan (app/core/security.py) actually gates on:
plan_status/plan_id/plan_started_at/plan_expires_at/active_payment_id.

Purely additive — no existing column is altered or dropped, no existing row
is touched. New profiles columns are nullable or have a safe default
("none" for plan_status), so every existing student account is simply
unpaid/unaffected until they actually purchase a plan.

RLS is enabled on both new tables immediately on creation, matching
migration 0021's fix for every other public table (this app talks to
Postgres only through its own DATABASE_URL/SQLAlchemy connection, never
through Supabase's PostgREST/anon-key path — see 0021's own note).

Revision ID: 0023
Revises: 0022
Create Date: 2026-08-25

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0023"
down_revision: Union[str, None] = "0022"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "plans",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(length=50), nullable=False, unique=True),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("price_inr", sa.Integer(), nullable=False),
        sa.Column("validity_days", sa.Integer(), nullable=False),
        sa.Column("features", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "payments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "student_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "plan_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("plans.id", ondelete="RESTRICT"), nullable=False
        ),
        sa.Column("gateway", sa.String(length=30), nullable=False, server_default="razorpay"),
        sa.Column("gateway_order_id", sa.String(length=100), nullable=False, unique=True),
        sa.Column("gateway_payment_id", sa.String(length=100), nullable=True),
        sa.Column(
            "status",
            sa.Enum("pending", "successful", "failed", name="payment_status"),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("amount_inr", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_payments_student_id", "payments", ["student_id"])

    # Unlike sa.Enum(...) used directly inside op.create_table(...) above
    # (payment_status — Alembic/SQLAlchemy auto-creates that type as part of
    # emitting CREATE TABLE), a type referenced from op.add_column() on an
    # *existing* table is not auto-created and must be created explicitly
    # first, or the ALTER TABLE fails with "type ... does not exist".
    profile_plan_status = sa.Enum("none", "pending", "active", "expired", name="profile_plan_status")
    profile_plan_status.create(op.get_bind(), checkfirst=True)
    op.add_column(
        "profiles",
        sa.Column(
            "plan_status",
            profile_plan_status,
            nullable=False,
            server_default="none",
        ),
    )
    op.add_column(
        "profiles",
        sa.Column("plan_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("plans.id", ondelete="SET NULL"), nullable=True),
    )
    op.add_column("profiles", sa.Column("plan_started_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("profiles", sa.Column("plan_expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "profiles",
        sa.Column(
            "active_payment_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("payments.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )

    op.execute('ALTER TABLE "plans" ENABLE ROW LEVEL SECURITY')
    op.execute('ALTER TABLE "payments" ENABLE ROW LEVEL SECURITY')


def downgrade() -> None:
    op.drop_column("profiles", "active_payment_id")
    op.drop_column("profiles", "plan_expires_at")
    op.drop_column("profiles", "plan_started_at")
    op.drop_column("profiles", "plan_id")
    op.drop_column("profiles", "plan_status")

    op.drop_index("ix_payments_student_id", table_name="payments")
    op.drop_table("payments")
    op.drop_table("plans")

    bind = op.get_bind()
    for enum_name in ("profile_plan_status", "payment_status"):
        sa.Enum(name=enum_name).drop(bind, checkfirst=True)
