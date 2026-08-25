import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, Integer, Numeric, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

DEMO_ATTEMPT_STATUSES = ("in_progress", "submitted")


class DemoAttempt(Base):
    """One row per anonymous /demo session (Phase 2 per Phase-Prompts.md).

    Deliberately has no foreign key to `profiles`/`tests`/`questions` — the
    demo is intentionally unauthenticated (see apps/web/src/app/demo/page.tsx)
    and its 20 questions are a static frontend bundle
    (apps/web/src/data/demoQuestions.ts), not rows in the real question
    bank, so there's nothing relational to attach this to. This table exists
    solely so the name entered before the test survives a refresh on the
    result page and stays durably tied to that one attempt — it is never
    read by Learning DNA, analytics, or any student-scoped endpoint.
    """

    __tablename__ = "demo_attempts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(
        Enum(*DEMO_ATTEMPT_STATUSES, name="demo_attempt_status"), nullable=False, default="in_progress"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    total_questions: Mapped[int | None] = mapped_column(Integer, nullable=True)
    correct_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    wrong_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    unattempted_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    score: Mapped[float | None] = mapped_column(Numeric, nullable=True)
    accuracy_percentage: Mapped[float | None] = mapped_column(Numeric, nullable=True)
    # [{subject, correct, total}, ...] — small, fixed-shape, never queried
    # by field, so JSONB beats a child table here.
    subject_breakdown: Mapped[list | None] = mapped_column(JSONB, nullable=True)
