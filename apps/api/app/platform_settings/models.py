import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class PlatformSettings(Base):
    """Singleton row (ADMIN_PANEL_BUILD.md Phase 12) — always exactly one
    row, id fixed at creation via get_or_create_settings(). Secrets never
    live here — those stay in env (app/core/config.py), reported to the
    admin UI as masked configured/not-configured booleans only, never
    editable from this table (see app/system_health and this module's own
    router for the read-only secret status list).

    Two fields have a real, live consumer, not just persistence:
    - maintenance_mode: checked by the student dashboard (app/student/
      page.tsx) to show a real banner.
    - default_test_seconds_per_question: overrides app/tests/service.py's
      NEET_SECONDS_PER_QUESTION constant for every future test generated,
      when set.
    """

    __tablename__ = "platform_settings"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    platform_name: Mapped[str] = mapped_column(String, nullable=False, default="ConceptDNA")
    support_email: Mapped[str] = mapped_column(String, nullable=False, default="")
    support_phone: Mapped[str | None] = mapped_column(String, nullable=True)
    maintenance_mode: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    default_test_seconds_per_question: Mapped[float | None] = mapped_column(Float, nullable=True)
    ai_model_choice: Mapped[str | None] = mapped_column(String, nullable=True)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
