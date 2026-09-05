import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class AdminAuditLog(Base):
    """One row per state-changing admin action (ADMIN_PANEL_BUILD.md Phase 2).

    Append-only, same convention as payments/phone_verification_attempts:
    never edited or deleted after being written, so — unlike most tables in
    this codebase — there's no updated_at; a row's meaning never changes
    after insert. `actor_id` RESTRICTs rather than CASCADEs: admin accounts
    are soft-deactivated, never hard-deleted (Rules.md), and even if one
    ever were removed, its past actions must stay attributable, not vanish
    with it. `entity_id` is a plain string (not a UUID FK) because the
    entities logged against span multiple tables (questions, uploads,
    consent_records, plans, …) with no single referential target.
    """

    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    actor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="RESTRICT"), nullable=False
    )
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # Column name "metadata" to match the ADMIN_PANEL_BUILD.md Phase 2 helper
    # signature (log_admin_action(..., metadata=...)); Python attribute is
    # `details` because SQLAlchemy's DeclarativeBase reserves `.metadata` —
    # same pattern already used by Question.extra -> column "metadata".
    details: Mapped[dict | None] = mapped_column("metadata", JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
