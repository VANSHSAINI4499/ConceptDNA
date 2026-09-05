import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class AdaptiveEngineConfig(Base):
    """A versioned, admin-editable override of the tunable constants in
    app/analytics/adaptive_practice.py (ADMIN_PANEL_BUILD.md Phase 10).
    Never edited in place — a new version is always inserted and marked
    active, the previous one deactivated, so the full tuning history stays
    visible (same versioned-not-overwritten convention as Coupons/Plans
    being retired rather than deleted).

    `config` only needs to hold the keys an admin actually chose to
    override — app/adaptive_engine/service.py's get_active_config_values
    merges it over the real module constants, so an incomplete/older
    config never breaks selection; a missing key just falls back to
    today's shipped default.
    """

    __tablename__ = "adaptive_engine_configs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    config: Mapped[dict] = mapped_column(JSONB, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
