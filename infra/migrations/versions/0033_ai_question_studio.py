"""AI Question Studio (ADMIN_PANEL_BUILD.md Phase 5): two new enum values,
no new tables.

`question_status` gains `extracted` and `draft` as new PRE-review states,
ahead of the existing `pending_review` — an admin-decided scoping choice:
`approved` stays the one and only student-eligibility gate everywhere it's
already checked (review queue, bulk-approve, and future test generation),
so none of that existing, tested pipeline code needs to change. `extracted`
is what AI Question Studio's generate step saves as-is; `draft` is what a
question becomes once an admin has edited it (see update_question in
app/admin/router.py). Both are pre-review states an admin explicitly
submits into the real, existing pending_review queue — never auto-promoted.

`ai_usage_stage` gains `question_generation`, for AI Question Studio's
generation calls to record through the existing AiUsageEvent/
generate_with_fallback choke point, same as every other AI stage.

Revision ID: 0033
Revises: 0032
Create Date: 2026-09-05

"""

from typing import Sequence, Union

from alembic import op

revision: str = "0033"
down_revision: Union[str, None] = "0032"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE question_status ADD VALUE IF NOT EXISTS 'extracted'")
        op.execute("ALTER TYPE question_status ADD VALUE IF NOT EXISTS 'draft'")
        op.execute("ALTER TYPE ai_usage_stage ADD VALUE IF NOT EXISTS 'question_generation'")


def downgrade() -> None:
    # Postgres has no ALTER TYPE ... DROP VALUE — same accepted trade-off
    # this project's other native enums already have (see 0027_milestones.py).
    pass
