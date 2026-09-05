"""AI Analysis (ADMIN_PANEL_BUILD.md Phase 10): a real, admin-triggered
Gemini-generated per-student/per-test performance analysis, routed through
the existing generate_with_fallback choke point (app/ai_pipeline/
gemini_router.py) exactly like the content-ingestion pipeline, so
ai_usage_events' cost/usage report covers it for free — hence the new
'student_analysis' stage value. Purely additive: new enum value + new
table, no existing column touched.

Revision ID: 0037
Revises: 0036
Create Date: 2026-09-05

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0037"
down_revision: Union[str, None] = "0036"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_ANALYSIS_STATUS = postgresql.ENUM("completed", "failed", name="student_ai_analysis_status")


def upgrade() -> None:
    # New Postgres enum values can't be added inside the same transaction
    # that might use them — same autocommit_block() technique migrations
    # 0009/0012/0013 already use for this exact enum.
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE ai_usage_stage ADD VALUE IF NOT EXISTS 'student_analysis'")

    op.create_table(
        "student_ai_analyses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("student_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("test_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tests.id", ondelete="CASCADE"), nullable=True),
        sa.Column("status", _ANALYSIS_STATUS, nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("strengths", postgresql.JSONB(), nullable=True),
        sa.Column("weaknesses", postgresql.JSONB(), nullable=True),
        sa.Column("recommended_actions", postgresql.JSONB(), nullable=True),
        sa.Column("model_used", sa.String(), nullable=True),
        sa.Column("prompt_snapshot", sa.Text(), nullable=True),
        sa.Column("raw_response_snapshot", sa.Text(), nullable=True),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("estimated_cost_usd", sa.Numeric(12, 8), nullable=True),
        sa.Column("response_time_ms", sa.Integer(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("generated_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("profiles.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_student_ai_analyses_student_id", "student_ai_analyses", ["student_id"])


def downgrade() -> None:
    op.drop_index("ix_student_ai_analyses_student_id", table_name="student_ai_analyses")
    op.drop_table("student_ai_analyses")
    _ANALYSIS_STATUS.drop(op.get_bind(), checkfirst=True)
    # Postgres has no ALTER TYPE ... DROP VALUE — the added enum value
    # ('student_analysis') is intentionally left in place on downgrade,
    # same precedent as every other additive enum-value migration here.
