import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base

# Reuses the existing "academic_standard" Postgres enum type (profiles.standard,
# questions.standard) rather than a new one — same three values, same concept.
STANDARDS = ("11th", "12th", "dropper")
MATERIAL_TYPES = ("pdf", "video", "note")

# This is a curated curriculum-reference taxonomy for admin-facing dropdowns
# and Study Material organization (ADMIN_PANEL_BUILD.md Phase 3) — a
# separate, additive hierarchy from questions.subject/chapter, which stay
# the AI classification pipeline's free-text output (Rules.md: the question
# bank's canonical structure is standard+subject; changing that needs an
# explicit ask, so this never becomes a FK on `questions`). Nothing here is
# ever hard-deleted (Rules.md — no destructive deletes of real data): the
# only "remove" operation exposed is is_active/is_published.


class Subject(Base):
    __tablename__ = "subjects"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    standard: Mapped[str] = mapped_column(Enum(*STANDARDS, name="academic_standard"), nullable=False)
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    chapters: Mapped[list["Chapter"]] = relationship(back_populates="subject", order_by="Chapter.order_index")

    __table_args__ = (UniqueConstraint("standard", "code", name="uq_subjects_standard_code"),)


class Chapter(Base):
    __tablename__ = "chapters"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    subject_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Relative weight in the exam / this subject's question distribution
    # (e.g. NEET weightage %) — informational for Create Test's composition
    # step (Phase 7), not enforced anywhere yet.
    weightage: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    subject: Mapped["Subject"] = relationship(back_populates="chapters")
    materials: Mapped[list["StudyMaterial"]] = relationship(back_populates="chapter")

    __table_args__ = (UniqueConstraint("subject_id", "name", name="uq_chapters_subject_name"),)


class StudyMaterial(Base):
    __tablename__ = "study_materials"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    subject_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=False
    )
    # Optional: material can be subject-wide (e.g. a full syllabus PDF) or
    # scoped to one chapter. SET NULL rather than CASCADE/RESTRICT — a
    # chapter being deactivated must never take a real uploaded file down
    # with it; the material just becomes subject-scoped.
    chapter_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("chapters.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    material_type: Mapped[str] = mapped_column(Enum(*MATERIAL_TYPES, name="study_material_type"), nullable=False)
    # Exactly one of these is set, enforced at the service layer (router):
    # storage_key for an uploaded pdf/note file (R2, via app/core/storage.py),
    # external_url for a video link. Not a DB CHECK constraint — this
    # codebase validates cross-field business rules in the router, not in
    # the schema (see e.g. approve_question's checks in admin/router.py).
    storage_key: Mapped[str | None] = mapped_column(String, nullable=True)
    external_url: Mapped[str | None] = mapped_column(String, nullable=True)
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    subject: Mapped["Subject"] = relationship()
    chapter: Mapped["Chapter | None"] = relationship(back_populates="materials")
