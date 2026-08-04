"""questions.upload_id FK: SET NULL -> CASCADE.

Real gap found via a genuine incident: deleting an Upload left its
Question/Option rows behind as orphans (upload_id set to NULL instead of
being removed), because the FK was ON DELETE SET NULL. This is exactly
backwards from every documented deletion workflow in this project (Memory.md
records at least one prior cleanup that intended to remove "the two stray
uploads and all their rows" but only the Upload rows actually went away) --
an orphaned Question with no parent Upload is dead weight with no valid
source-provenance, and a system-wide "classify everything unclassified"
sweep will keep finding and choking on it forever. options.question_id
already cascades correctly; this brings upload_id in line with that.

Revision ID: 0010
Revises: 0009
Create Date: 2026-08-04

"""

from typing import Sequence, Union

from alembic import op

revision: str = "0010"
down_revision: Union[str, None] = "0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint("fk_questions_upload_id", "questions", type_="foreignkey")
    op.create_foreign_key(
        "fk_questions_upload_id", "questions", "uploads", ["upload_id"], ["id"], ondelete="CASCADE"
    )


def downgrade() -> None:
    op.drop_constraint("fk_questions_upload_id", "questions", type_="foreignkey")
    op.create_foreign_key(
        "fk_questions_upload_id", "questions", "uploads", ["upload_id"], ["id"], ondelete="SET NULL"
    )
