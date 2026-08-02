"""Job state machine hardening: 'paused'/'cancelled' status values + a
last_progress_at heartbeat column on all four job tables (extraction_jobs,
classification_jobs, validation_jobs, answer_key_jobs).

Motivated by a real incident: an answer-key job's worker process was
externally killed mid-run, leaving the job row stuck in "running" forever
with no way to tell it was actually dead versus genuinely still in
progress. last_progress_at lets a stale-job check (app/core/jobs.py) tell
the difference and flip a dead job to "paused" instead of leaving it stuck.

Revision ID: 0009
Revises: 0008
Create Date: 2026-08-01

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: Union[str, None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JOB_STATUS_ENUMS = ("job_status", "classification_job_status", "validation_job_status", "answer_key_job_status")
JOB_TABLES = ("extraction_jobs", "classification_jobs", "validation_jobs", "answer_key_jobs")


def upgrade() -> None:
    # ALTER TYPE ... ADD VALUE cannot run inside the migration's normal
    # transaction (a new enum value can't be used in the same transaction
    # that added it) — autocommit_block() is Alembic's documented way around
    # that.
    with op.get_context().autocommit_block():
        for enum_name in JOB_STATUS_ENUMS:
            op.execute(f"ALTER TYPE {enum_name} ADD VALUE IF NOT EXISTS 'paused'")
            op.execute(f"ALTER TYPE {enum_name} ADD VALUE IF NOT EXISTS 'cancelled'")

    for table in JOB_TABLES:
        op.add_column(table, sa.Column("last_progress_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    for table in JOB_TABLES:
        op.drop_column(table, "last_progress_at")
    # Postgres has no DROP VALUE for enums — removing 'paused'/'cancelled'
    # would require rebuilding each type (new type, migrate column, drop
    # old, rename) for no real benefit since unused values are harmless.
    # Same pragmatic tradeoff as migration 0006's downgrade.
