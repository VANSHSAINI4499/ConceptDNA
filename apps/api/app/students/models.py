import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

STANDARDS = ("11th", "12th", "dropper")


class Batch(Base):
    """A cohort of students (ADMIN_PANEL_BUILD.md Phase 4). Never hard-deleted
    (Rules.md) — is_active only. profiles.batch_id SET NULLs when a batch is
    deactivated, so deactivating one never orphans a student's own account."""

    __tablename__ = "batches"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    standard: Mapped[str | None] = mapped_column(Enum(*STANDARDS, name="academic_standard"), nullable=True)
    code: Mapped[str | None] = mapped_column(String(30), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
