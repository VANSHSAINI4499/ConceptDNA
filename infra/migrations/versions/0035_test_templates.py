"""Test templates (ADMIN_PANEL_BUILD.md Phase 7): admin-authored tests
assignable to a batch or individual students. Purely additive — the
existing Test/TestQuestion/Attempt/AttemptAnswer pipeline (student
self-generated diagnostic/practice/mock/milestone tests) is completely
untouched.

Design (confirmed with the user before building): a template is authored
and its question set picked/auto-selected, then "assign to a batch/student"
immediately fans out real Test + TestQuestion rows (one per matching
student) using the *existing* Test table exactly as today — same
attempt/submission/scoring/analytics pipeline, no new code path there.
`tests.template_id` is the only touch to that table: a nullable, purely
informational provenance column (same pattern as questions.upload_id) that
lets Test Library query "which real Test rows came from this template" and
prevents assigning the same student twice.

`test_templates.status` (draft/published/archived) is the template's own
lifecycle — distinct from `tests.status` (in_progress/submitted/abandoned),
which is a real attempt's lifecycle and is untouched.

Revision ID: 0035
Revises: 0034
Create Date: 2026-09-05

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0035"
down_revision: Union[str, None] = "0034"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_TEST_TYPE = postgresql.ENUM("diagnostic", "practice", "mock", "milestone", name="test_type", create_type=False)
_ACADEMIC_STANDARD = postgresql.ENUM("11th", "12th", "dropper", name="academic_standard", create_type=False)
_TEMPLATE_STATUS = postgresql.ENUM("draft", "published", "archived", name="test_template_status")


def upgrade() -> None:
    op.create_table(
        "test_templates",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("test_type", _TEST_TYPE, nullable=False),
        sa.Column("standard", _ACADEMIC_STANDARD, nullable=False),
        # question_count, difficulty_mix, marking_scheme, duration_minutes —
        # same "config JSONB" convention as tests.config.
        sa.Column("config", postgresql.JSONB, nullable=False, server_default="{}"),
        sa.Column("status", _TEMPLATE_STATUS, nullable=False, server_default="draft"),
        sa.Column("available_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column("available_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("profiles.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "test_template_questions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "template_id", postgresql.UUID(as_uuid=True),
            sa.ForeignKey("test_templates.id", ondelete="CASCADE"), nullable=False,
        ),
        sa.Column(
            "question_id", postgresql.UUID(as_uuid=True),
            sa.ForeignKey("questions.id", ondelete="RESTRICT"), nullable=False,
        ),
        sa.Column("order_index", sa.Integer(), nullable=False),
    )
    op.create_index("ix_test_template_questions_template_id", "test_template_questions", ["template_id"])

    op.create_table(
        "test_template_assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "template_id", postgresql.UUID(as_uuid=True),
            sa.ForeignKey("test_templates.id", ondelete="CASCADE"), nullable=False,
        ),
        # Exactly one of these is set — a batch-wide assignment or one
        # student — enforced at the service layer (this codebase's
        # convention: business rules in the router, not a DB CHECK).
        sa.Column("batch_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("batches.id", ondelete="SET NULL"), nullable=True),
        sa.Column("student_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True),
        sa.Column(
            "assigned_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("profiles.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("student_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("assigned_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_test_template_assignments_template_id", "test_template_assignments", ["template_id"])

    op.add_column(
        "tests",
        sa.Column(
            "template_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("test_templates.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index("ix_tests_template_id", "tests", ["template_id"])


def downgrade() -> None:
    op.drop_index("ix_tests_template_id", table_name="tests")
    op.drop_column("tests", "template_id")
    op.drop_index("ix_test_template_assignments_template_id", table_name="test_template_assignments")
    op.drop_table("test_template_assignments")
    op.drop_index("ix_test_template_questions_template_id", table_name="test_template_questions")
    op.drop_table("test_template_questions")
    op.drop_table("test_templates")
    _TEMPLATE_STATUS.drop(op.get_bind(), checkfirst=True)
