"""Add bookmarks — question-level bookmarks persisted server-side (Phase 2,
phases_of_question.md). Previously the Bookmarks page had no backing model
at all; this is purely additive, no existing table/column touched.

One row per (student, question), enforced by a unique constraint so
toggling twice can never create a duplicate. `question_id` cascades
(bookmarks are disposable "save for later" convenience data, not an audit
record — unlike test_questions/attempt_answers, which RESTRICT deletion
because they're a historical record that must never silently lose its
reference). `source_test_id` is optional context (which test the student
was in when they bookmarked) and SET NULLs if that test is ever deleted,
rather than taking the bookmark down with it.

Revision ID: 0026
Revises: 0025
Create Date: 2026-08-27

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0026"
down_revision: Union[str, None] = "0025"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "bookmarks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "student_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "question_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("questions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "source_test_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tests.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("student_id", "question_id", name="uq_bookmarks_student_question"),
    )
    op.create_index("ix_bookmarks_student_id", "bookmarks", ["student_id"])


def downgrade() -> None:
    op.drop_index("ix_bookmarks_student_id", table_name="bookmarks")
    op.drop_table("bookmarks")
