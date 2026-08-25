"""Phase 4 — automated confirmation email (Phase-Prompts.md).

Adds `payments.confirmation_email_sent_at`, deliberately independent of
`payments.status` — a webhook retry needs to be able to retry *just* the
email without re-running enrollment/activation (see
app/billing/service.py's apply_webhook_event). Null means "not sent yet,"
never cleared once set, so it also answers "was the confirmation email
actually sent" for support/debugging.

Purely additive — one nullable column, no existing row touched.

Revision ID: 0024
Revises: 0023
Create Date: 2026-08-25

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0024"
down_revision: Union[str, None] = "0023"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("payments", sa.Column("confirmation_email_sent_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("payments", "confirmation_email_sent_at")
