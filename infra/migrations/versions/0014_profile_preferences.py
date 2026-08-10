"""Add student-configurable, purely cosmetic preference columns to
profiles: target_exam_year, theme_preference, font_size_preference.

All three are nullable with no server default — a null value means "use
the frontend's own built-in default" (NEET 2026 / standard paper /
standard font), exactly matching the existing frontend fallback behavior.
Additive-only, no backfill needed, no risk to existing rows.

Revision ID: 0014
Revises: 0013
Create Date: 2026-08-10

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0014"
down_revision: Union[str, None] = "0013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    theme_enum = sa.Enum("standard", "high-contrast", name="theme_preference")
    font_enum = sa.Enum("standard", "large", name="font_size_preference")
    # Postgres ENUM types aren't auto-created by add_column the way
    # create_table does it — must create the type explicitly first.
    theme_enum.create(bind, checkfirst=True)
    font_enum.create(bind, checkfirst=True)

    op.add_column("profiles", sa.Column("target_exam_year", sa.Integer(), nullable=True))
    op.add_column("profiles", sa.Column("theme_preference", theme_enum, nullable=True))
    op.add_column("profiles", sa.Column("font_size_preference", font_enum, nullable=True))


def downgrade() -> None:
    op.drop_column("profiles", "font_size_preference")
    op.drop_column("profiles", "theme_preference")
    op.drop_column("profiles", "target_exam_year")
    sa.Enum(name="theme_preference").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="font_size_preference").drop(op.get_bind(), checkfirst=True)
