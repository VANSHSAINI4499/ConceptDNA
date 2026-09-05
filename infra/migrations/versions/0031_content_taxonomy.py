"""Add subjects, chapters, study_materials — the admin-managed curriculum
taxonomy (ADMIN_PANEL_BUILD.md Phase 3). Purely additive; no existing table
or column touched.

This is deliberately separate from questions.subject/chapter, which stay the
AI classification pipeline's free-text output — Rules.md's "question bank is
canonically organized by standard+subject" and the build spec's "changing
the question-bank canonical structure" ask-first rule both mean this new
taxonomy is not wired as a FK onto `questions` in this migration.

`standard` reuses the existing "academic_standard" enum type (created in
migration 0028) rather than creating a duplicate — same convention that
migration already used for its own later tables (create_type=False).

Nothing here is ever hard-deleted by the API (is_active/is_published only),
so there's no soft-delete column beyond those two flags.

Revision ID: 0031
Revises: 0030
Create Date: 2026-09-05

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0031"
down_revision: Union[str, None] = "0030"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_ACADEMIC_STANDARD = postgresql.ENUM("11th", "12th", "dropper", name="academic_standard", create_type=False)
_MATERIAL_TYPE = postgresql.ENUM("pdf", "video", "note", name="study_material_type")


def upgrade() -> None:
    op.create_table(
        "subjects",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("standard", _ACADEMIC_STANDARD, nullable=False),
        sa.Column("code", sa.String(length=20), nullable=False),
        sa.Column("order_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("standard", "code", name="uq_subjects_standard_code"),
    )

    op.create_table(
        "chapters",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "subject_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("subjects.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("order_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("weightage", sa.Float(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("subject_id", "name", name="uq_chapters_subject_name"),
    )
    op.create_index("ix_chapters_subject_id", "chapters", ["subject_id"])

    op.create_table(
        "study_materials",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "subject_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("subjects.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "chapter_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("chapters.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("material_type", _MATERIAL_TYPE, nullable=False),
        sa.Column("storage_key", sa.String(), nullable=True),
        sa.Column("external_url", sa.String(), nullable=True),
        sa.Column("is_published", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column(
            "uploaded_by",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("profiles.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_study_materials_subject_id", "study_materials", ["subject_id"])
    op.create_index("ix_study_materials_chapter_id", "study_materials", ["chapter_id"])


def downgrade() -> None:
    op.drop_index("ix_study_materials_chapter_id", table_name="study_materials")
    op.drop_index("ix_study_materials_subject_id", table_name="study_materials")
    op.drop_table("study_materials")
    _MATERIAL_TYPE.drop(op.get_bind(), checkfirst=True)

    op.drop_index("ix_chapters_subject_id", table_name="chapters")
    op.drop_table("chapters")

    op.drop_table("subjects")
