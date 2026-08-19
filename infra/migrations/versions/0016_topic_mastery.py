"""Add topic_mastery — the Learning DNA engine's persisted per-(student,
subject, topic) state (Phase 5, Phases.md). Recomputed synchronously right
after each submitted attempt (never in_progress/abandoned — see the
Attempt model's own docstring, which already anticipated this).

Revision ID: 0016
Revises: 0015
Create Date: 2026-08-20

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0016"
down_revision: Union[str, None] = "0015"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "topic_mastery",
        sa.Column("id", sa.dialects.postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "student_id",
            sa.dialects.postgresql.UUID(as_uuid=True),
            sa.ForeignKey("profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("subject", sa.String(), nullable=False),
        sa.Column("topic", sa.String(), nullable=False),
        sa.Column("accuracy_mastery", sa.Float(), nullable=False),
        sa.Column("speed_mastery", sa.Float(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("questions_attempted", sa.Integer(), nullable=False),
        sa.Column("questions_correct", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("student_id", "subject", "topic", name="uq_topic_mastery_student_subject_topic"),
    )
    op.create_index("ix_topic_mastery_student_id", "topic_mastery", ["student_id"])


def downgrade() -> None:
    op.drop_index("ix_topic_mastery_student_id", table_name="topic_mastery")
    op.drop_table("topic_mastery")
