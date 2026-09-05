"""Question Bank (ADMIN_PANEL_BUILD.md Phase 6): is_retired + tags on
questions. Purely additive.

is_retired is the soft-retirement flag CLAUDE.md's project facts and the
build spec both describe for the old ~1,814-question bank — confirmed via a
full-repo audit that it didn't exist anywhere yet (the old bank is currently
only implicitly distinguished by standard IS NULL, from migration 0028).
Never a DELETE — Question Bank's browser hides retired questions by default
with a toggle to show them, and a retired question is excluded only from
*new* test generation (Phase 7), never from tests that already reference it.

tags is a plain text array for Question Bank's tag filter — a genuinely new,
freeform field, not a replacement for subject/chapter/topic (unchanged).

Revision ID: 0034
Revises: 0033
Create Date: 2026-09-05

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0034"
down_revision: Union[str, None] = "0033"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("questions", sa.Column("is_retired", sa.Boolean(), nullable=False, server_default="false"))
    op.add_column(
        "questions",
        sa.Column("tags", postgresql.ARRAY(sa.String()), nullable=False, server_default="{}"),
    )
    op.create_index("ix_questions_is_retired", "questions", ["is_retired"])


def downgrade() -> None:
    op.drop_index("ix_questions_is_retired", table_name="questions")
    op.drop_column("questions", "tags")
    op.drop_column("questions", "is_retired")
