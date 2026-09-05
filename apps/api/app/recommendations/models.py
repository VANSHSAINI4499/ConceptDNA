import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class RecommendationPin(Base):
    """An admin's manual annotation on top of the real, live-computed
    Recovery Engine output (app/recovery_engine/service.py) for one
    student — ADMIN_PANEL_BUILD.md Phase 10's "manual override/pin".

    Deliberately does NOT change what get_recovery_missions returns to
    the student — the real recommendation engine is untouched; this is
    an admin-facing tracking/follow-up note ("flagged this topic for a
    mentor call"), never a silent substitution of the algorithm's output.
    Soft-disable only (is_active) — never deleted, so the history of what
    was pinned and why stays intact.
    """

    __tablename__ = "recommendation_pins"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    subject: Mapped[str] = mapped_column(String, nullable=False)
    topic: Mapped[str] = mapped_column(String, nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    pinned_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
