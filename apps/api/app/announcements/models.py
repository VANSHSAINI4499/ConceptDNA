import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

ANNOUNCEMENT_TARGET_TYPES = ("all", "batch", "plan")
ANNOUNCEMENT_STATUSES = ("draft", "scheduled", "published", "archived")


class Announcement(Base):
    """A banner/post shown on the student dashboard (ADMIN_PANEL_BUILD.md
    Phase 11) — visibility to a given student is computed live from
    `status`/`starts_at`/`ends_at`/targeting (see
    app/announcements/service.py's get_active_announcements_for_student),
    never a separate "is this visible now" flag that could drift out of
    sync. Soft-disable only (`archived`), never deleted."""

    __tablename__ = "announcements"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String, nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    target_type: Mapped[str] = mapped_column(Enum(*ANNOUNCEMENT_TARGET_TYPES, name="announcement_target_type"), nullable=False)
    target_batch_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("batches.id", ondelete="CASCADE"), nullable=True
    )
    target_plan_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("plans.id", ondelete="CASCADE"), nullable=True
    )
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(Enum(*ANNOUNCEMENT_STATUSES, name="announcement_status"), nullable=False, default="draft")
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
