"""Platform Settings (ADMIN_PANEL_BUILD.md Phase 12): a singleton,
admin-editable settings row. Secrets never live here — those stay in env
(app/core/config.py), reported to the admin UI as masked configured/
not-configured booleans computed at request time, never persisted.
Purely additive; seeds exactly one default row.

Revision ID: 0044
Revises: 0043
Create Date: 2026-09-05

"""

import uuid
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0044"
down_revision: Union[str, None] = "0043"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    settings_table = op.create_table(
        "platform_settings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("platform_name", sa.String(), nullable=False, server_default="ConceptDNA"),
        sa.Column("support_email", sa.String(), nullable=False, server_default=""),
        sa.Column("support_phone", sa.String(), nullable=True),
        sa.Column("maintenance_mode", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("default_test_seconds_per_question", sa.Float(), nullable=True),
        sa.Column("ai_model_choice", sa.String(), nullable=True),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.bulk_insert(settings_table, [{"id": uuid.uuid4(), "platform_name": "ConceptDNA", "support_email": ""}])


def downgrade() -> None:
    op.drop_table("platform_settings")
