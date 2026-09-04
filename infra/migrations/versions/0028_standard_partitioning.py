"""New question-bank pipeline, Phase 3 (QUESTION-BANK-PIPELINE-PLAN.md):
standard partitioning + source-document/test-paper audit tables.

Additive only — no existing table, column, row, or query is touched. The
old single-PDF `uploads`/`extraction_jobs` pipeline and its 1,811 existing
questions are completely untouched by this migration.

New shared enum `academic_standard` (11th|12th|dropper) — the ONLY product
classification the plan allows (never milestone/phase). Reused across four
columns (questions.standard, profiles.standard, source_documents.
category_at_ingestion, test_papers.standard) since they are the exact same
domain of values, not four separate concepts — unlike this codebase's
existing precedent of one enum type per job-status column (those really are
independently-versioned concepts; see Memory.md). Deliberately typed
"academic_standard", not "standard", so it reads unambiguous next to the
pre-existing, unrelated "standard" VALUE on profiles.theme_preference.

`questions.standard` and `profiles.standard` are nullable at the DB level on
purpose: 1,811 existing questions and all existing students have no value,
and backfilling one would be fabricating data the plan's own §0 forbids.
Required-ness is enforced at the application layer for the new ingestion
pipeline and at onboarding for new students; existing rows stay NULL until
an Admin explicitly backfills them. `source_documents.category_at_ingestion`
and `test_papers.standard` ARE NOT NULL — both only ever come from the new
pipeline, where an Admin always selects a standard at upload time.

New tables get Row-Level Security enabled with zero policies, matching
migration 0021's established posture (PostgREST default-deny; the app's own
DATABASE_URL connection is the table owner and is unaffected).

Revision ID: 0028
Revises: 0027
Create Date: 2026-09-03

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0028"
down_revision: Union[str, None] = "0027"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

STANDARDS = ("11th", "12th", "dropper")


def _standard_enum(create_type: bool) -> postgresql.ENUM:
    # postgresql.ENUM specifically, not the generic sa.Enum: create_type=False
    # does not reliably propagate through sa.Enum's dialect adaptation when
    # reused across create_table calls (confirmed live — sa.Enum(...,
    # create_type=False) still attempted CREATE TYPE and hit DuplicateObject
    # on the second create_table using this type; postgresql.ENUM does not).
    return postgresql.ENUM(*STANDARDS, name="academic_standard", create_type=create_type)


def upgrade() -> None:
    bind = op.get_bind()

    # Postgres ENUM types aren't auto-created by add_column the way
    # create_table does it — same fix migrations 0014/0019 needed. Create
    # once here; every later reference passes create_type=False.
    _standard_enum(create_type=True).create(bind, checkfirst=True)

    # --- questions: new columns (nullable — see module docstring) ---
    op.add_column("questions", sa.Column("standard", _standard_enum(create_type=False), nullable=True))
    op.add_column("questions", sa.Column("question_number", sa.Integer(), nullable=True))
    op.add_column("questions", sa.Column("fingerprint", sa.String(), nullable=True))
    op.add_column("questions", sa.Column("source_document_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("questions", sa.Column("answer_mapping_confidence", sa.Float(), nullable=True))

    # --- profiles: new column ---
    op.add_column("profiles", sa.Column("standard", _standard_enum(create_type=False), nullable=True))

    # --- source_documents ---
    op.create_table(
        "source_documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("file_name", sa.String(), nullable=False),
        sa.Column("file_hash", sa.String(), nullable=False),
        sa.Column(
            "document_type",
            sa.Enum("question_paper", "answer_key_solutions", name="document_type"),
            nullable=False,
        ),
        sa.Column(
            "source_type",
            sa.Enum("manual_upload", "google_drive", name="source_type"),
            nullable=False,
            server_default="manual_upload",
        ),
        sa.Column("uploaded_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("category_at_ingestion", _standard_enum(create_type=False), nullable=False),
        sa.Column("source_folder_label", sa.String(), nullable=True),
        sa.Column("source_page_count", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["uploaded_by"], ["profiles.id"], ondelete="RESTRICT"),
    )

    # --- test_papers ---
    op.create_table(
        "test_papers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("test_name", sa.String(), nullable=False),
        sa.Column("phase", sa.String(), nullable=True),
        sa.Column("test_date", sa.Date(), nullable=True),
        sa.Column("test_code", sa.String(), nullable=True),
        sa.Column("standard", _standard_enum(create_type=False), nullable=False),
        sa.Column("source_question_document_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("source_solution_document_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "ingestion_status",
            sa.Enum(
                "uploaded", "processing", "extracting", "mapping", "validating",
                "needs_review", "completed", "failed",
                name="test_paper_ingestion_status",
            ),
            nullable=False,
            server_default="uploaded",
        ),
        sa.Column("validation_status", sa.String(), nullable=True),
        sa.Column("total_questions", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            onupdate=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["source_question_document_id"], ["source_documents.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["source_solution_document_id"], ["source_documents.id"], ondelete="SET NULL"
        ),
    )

    # questions.source_document_id's FK can only be created now that
    # source_documents exists.
    op.create_foreign_key(
        "fk_questions_source_document_id",
        "questions",
        "source_documents",
        ["source_document_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # --- indexes ---
    # The future test-generation query (tests/service.py:_candidates) filters
    # standard + subject together — see the Phase 1/2 dependency map.
    op.create_index("ix_questions_standard_subject", "questions", ["standard", "subject"])
    op.create_index("ix_questions_fingerprint", "questions", ["fingerprint"])
    op.create_index("ix_questions_source_document_id", "questions", ["source_document_id"])
    op.create_index("ix_questions_question_number", "questions", ["question_number"])
    # Idempotency (plan §6): exact-file re-upload rejects with a DB-enforced
    # 409, not just an application-level check.
    op.create_index("ix_source_documents_file_hash", "source_documents", ["file_hash"], unique=True)
    op.create_index("ix_test_papers_standard", "test_papers", ["standard"])
    op.create_index(
        "ix_test_papers_source_question_document_id", "test_papers", ["source_question_document_id"]
    )
    op.create_index(
        "ix_test_papers_source_solution_document_id", "test_papers", ["source_solution_document_id"]
    )

    # RLS — same default-deny posture as migration 0021 for every other
    # public table; nothing queries these through PostgREST/anon key.
    op.execute('ALTER TABLE "source_documents" ENABLE ROW LEVEL SECURITY')
    op.execute('ALTER TABLE "test_papers" ENABLE ROW LEVEL SECURITY')


def downgrade() -> None:
    op.execute('ALTER TABLE "test_papers" DISABLE ROW LEVEL SECURITY')
    op.execute('ALTER TABLE "source_documents" DISABLE ROW LEVEL SECURITY')

    op.drop_index("ix_test_papers_source_solution_document_id", table_name="test_papers")
    op.drop_index("ix_test_papers_source_question_document_id", table_name="test_papers")
    op.drop_index("ix_test_papers_standard", table_name="test_papers")
    op.drop_index("ix_source_documents_file_hash", table_name="source_documents")
    op.drop_index("ix_questions_question_number", table_name="questions")
    op.drop_index("ix_questions_source_document_id", table_name="questions")
    op.drop_index("ix_questions_fingerprint", table_name="questions")
    op.drop_index("ix_questions_standard_subject", table_name="questions")

    op.drop_constraint("fk_questions_source_document_id", "questions", type_="foreignkey")

    op.drop_table("test_papers")
    op.drop_table("source_documents")

    op.drop_column("profiles", "standard")
    op.drop_column("questions", "answer_mapping_confidence")
    op.drop_column("questions", "source_document_id")
    op.drop_column("questions", "fingerprint")
    op.drop_column("questions", "question_number")
    op.drop_column("questions", "standard")

    bind = op.get_bind()
    for enum_name in ("test_paper_ingestion_status", "source_type", "document_type", "academic_standard"):
        sa.Enum(name=enum_name).drop(bind, checkfirst=True)
