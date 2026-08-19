import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class TopicMastery(Base):
    """The Learning DNA engine's persisted state — one row per (student,
    subject, topic), recomputed synchronously right after each submitted
    attempt (app/tests/service.py's finalize_attempt), never from an
    in-progress or abandoned one.

    accuracy_mastery is Bayesian-shrunk toward 50 by sample size (a topic
    with 1/1 correct doesn't read as 100% mastery) — see
    app/analytics/mastery.py for the exact formula. speed_mastery is
    relative to the student's own overall average time per question, not
    an absolute benchmark. confidence (0-1) is a function of
    questions_attempted alone — it answers "how much do we actually know
    about this topic," not "how good is the student at it," and drives
    the helix strand's width/opacity on the frontend (Design.md).
    """

    __tablename__ = "topic_mastery"
    __table_args__ = (UniqueConstraint("student_id", "subject", "topic", name="uq_topic_mastery_student_subject_topic"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    subject: Mapped[str] = mapped_column(String, nullable=False)
    topic: Mapped[str] = mapped_column(String, nullable=False)

    accuracy_mastery: Mapped[float] = mapped_column(Float, nullable=False)
    speed_mastery: Mapped[float] = mapped_column(Float, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)

    questions_attempted: Mapped[int] = mapped_column(Integer, nullable=False)
    questions_correct: Mapped[int] = mapped_column(Integer, nullable=False)

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
