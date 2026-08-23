"""Enables Row-Level Security on every public table, closing a live
production exposure: Supabase's PostgREST layer serves any table in the
`public` schema to whoever holds NEXT_PUBLIC_SUPABASE_ANON_KEY — which is,
by design, embedded in the frontend bundle and therefore public — unless
RLS blocks it. Confirmed via Supabase's own security advisor that all 19
public tables (profiles, attempts, attempt_answers, questions, options,
consent_records, phone_verification_attempts, and every job/audit table)
had RLS disabled.

No policies are added, deliberately: confirmed by grep that neither
apps/web nor apps/api ever query these tables through Supabase's
PostgREST/table API (`supabase.from(...)`) — the frontend uses Supabase
only for Auth, the backend's only Supabase-client usage is Storage (with
the service-role key, in app/core/storage.py). Every real read/write goes
through FastAPI's own DATABASE_URL connection via SQLAlchemy, which
connects as the tables' owning role — Postgres RLS does not restrict the
owner unless FORCE ROW LEVEL SECURITY is also set (not done here), so
Alembic and the application are completely unaffected. This migration
purely removes the anon-key PostgREST path, which nothing legitimately
uses, without adding a single policy anywhere. If Supabase's table API is
ever intentionally used in the future, add explicit policies then — RLS
enabled with zero policies is a hard default-deny for every non-owner
role, which is exactly the safe posture wanted here.

Revision ID: 0021
Revises: 0020
Create Date: 2026-08-23

"""

from typing import Sequence, Union

from alembic import op

revision: str = "0021"
down_revision: Union[str, None] = "0020"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLES = [
    "alembic_version",
    "profiles",
    "consent_records",
    "phone_verification_attempts",
    "uploads",
    "extraction_jobs",
    "classification_jobs",
    "validation_jobs",
    "answer_key_jobs",
    "unified_ai_jobs",
    "verification_jobs",
    "questions",
    "options",
    "ai_usage_events",
    "topic_mastery",
    "tests",
    "test_questions",
    "attempts",
    "attempt_answers",
]


def upgrade() -> None:
    for table in TABLES:
        op.execute(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY')


def downgrade() -> None:
    for table in reversed(TABLES):
        op.execute(f'ALTER TABLE "{table}" DISABLE ROW LEVEL SECURITY')
