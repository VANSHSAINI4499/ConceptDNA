"""ai_usage_events table: real, measured per-call Gemini usage/cost tracking.

Recorded at the single choke point every AI stage now shares
(app/ai_pipeline/gemini_router.py's generate_with_fallback, added in the
API-key-rotation change) — one row per real API call/attempt, success or
failure, with actual token counts from the response's usage_metadata (not
estimated), which model + key index served it, image count, latency, and
computed cost. Powers scripts/ai_cost_report.py and any future dashboard.

Revision ID: 0011
Revises: 0010
Create Date: 2026-08-04

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0011"
down_revision: Union[str, None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "ai_usage_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column(
            "stage",
            sa.Enum("extraction", "classification", "answer_key", "validation", name="ai_usage_stage"),
            nullable=False,
        ),
        sa.Column("upload_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("key_index", sa.Integer(), nullable=False),
        sa.Column("model", sa.String(), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("images_sent", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("response_time_ms", sa.Integer(), nullable=False),
        sa.Column("estimated_cost_usd", sa.Numeric(12, 8), nullable=True),
        sa.Column("success", sa.Boolean(), nullable=False),
        sa.Column("error_type", sa.String(), nullable=True),
        # Deliberately SET NULL, not CASCADE (opposite of questions.upload_id,
        # migration 0010) -- a usage/cost event is a historical financial
        # record of money actually spent, and should survive an upload
        # being deleted, unlike an orphaned Question with no content value.
        sa.ForeignKeyConstraint(["upload_id"], ["uploads.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_ai_usage_events_upload_id", "ai_usage_events", ["upload_id"])
    op.create_index("ix_ai_usage_events_stage", "ai_usage_events", ["stage"])
    op.create_index("ix_ai_usage_events_created_at", "ai_usage_events", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_ai_usage_events_created_at", table_name="ai_usage_events")
    op.drop_index("ix_ai_usage_events_stage", table_name="ai_usage_events")
    op.drop_index("ix_ai_usage_events_upload_id", table_name="ai_usage_events")
    op.drop_table("ai_usage_events")

    bind = op.get_bind()
    sa.Enum(name="ai_usage_stage").drop(bind, checkfirst=True)
