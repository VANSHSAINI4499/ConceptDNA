"""Add options.image_url — a real, admin-cropped image asset for
option_type="image" options. Closes the image-option asset-preservation
gap: the extraction pipeline only ever stored an AI-written text
description for these (see app/ai_pipeline/prompts.py), never the
actual structural formula/diagram. The source page image each question
was extracted from is already persisted (source_page_image_url), so no
data is lost — this column is where an admin's manual crop of that page
gets stored once taken (app/admin/router.py's crop-image endpoint).

Revision ID: 0017
Revises: 0016
Create Date: 2026-08-21

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0017"
down_revision: Union[str, None] = "0016"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("options", sa.Column("image_url", sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column("options", "image_url")
