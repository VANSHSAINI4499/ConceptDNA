import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

TEST_TEMPLATE_TYPES = ("diagnostic", "practice", "mock")
TEST_TEMPLATE_STATUSES = ("draft", "published", "archived")
STANDARDS = ("11th", "12th", "dropper")


class TestTemplate(Base):
    """An admin-authored test (ADMIN_PANEL_BUILD.md Phase 7) — distinct
    from a real Test row (app/tests/models.py), which stays a student's own
    attempt instance. Assigning this to a batch/student fans out real
    Test + TestQuestion rows immediately (see service.py); this row and its
    questions are the reusable definition, never attempted directly."""

    __tablename__ = "test_templates"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    test_type: Mapped[str] = mapped_column(Enum(*TEST_TEMPLATE_TYPES, name="test_type"), nullable=False)
    standard: Mapped[str] = mapped_column(Enum(*STANDARDS, name="academic_standard"), nullable=False)
    # question_count, difficulty_mix, marking_scheme {correct, incorrect},
    # duration_minutes — same "config JSONB" convention as tests.config.
    config: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(Enum(*TEST_TEMPLATE_STATUSES, name="test_template_status"), nullable=False, default="draft")
    available_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    available_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class TestTemplateQuestion(Base):
    __tablename__ = "test_template_questions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    template_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("test_templates.id", ondelete="CASCADE"), nullable=False
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("questions.id", ondelete="RESTRICT"), nullable=False
    )
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)


class TestTemplateAssignment(Base):
    """Audit/history record of who a template was assigned to — the real
    fan-out (Test rows) already happened at assignment time; this exists so
    Test Library can show assignment history and re-assigning a batch
    doesn't double-assign a student already covered by an earlier
    assignment (see service.py)."""

    __tablename__ = "test_template_assignments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    template_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("test_templates.id", ondelete="CASCADE"), nullable=False
    )
    batch_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("batches.id", ondelete="SET NULL"), nullable=True
    )
    student_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True
    )
    assigned_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="RESTRICT"), nullable=False
    )
    student_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
