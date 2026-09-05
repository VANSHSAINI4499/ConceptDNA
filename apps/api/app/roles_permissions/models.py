import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

# The canonical 36 admin sidebar modules (ADMIN_PANEL_BUILD.md §1) — kept in
# lockstep with apps/web/src/lib/admin-permissions.ts's AdminModule union.
# This is what a "permission" actually is in this MVP: visibility of one
# admin sidebar section, never a finer-grained action-level permission.
PERMISSION_KEYS = (
    "dashboard", "analytics",
    "students", "consent-review", "batches", "enrollments",
    "study-material", "subjects", "chapters",
    "test-library", "create-test", "live-tests", "test-analytics",
    "question-bank", "question-papers", "ai-question-studio", "review-queue",
    "question-analytics", "uploads", "bulk-approve", "integrity-review", "failed-jobs",
    "ai-analysis", "adaptive-engine", "recommendations",
    "notifications", "announcements", "support-tickets",
    "subscriptions", "payments", "coupons",
    "admin-users", "roles-permissions", "audit-logs", "system-health", "settings",
)


class Role(Base):
    """MVP ships exactly two roles — student and admin (Rules.md) — seeded
    by migration 0043. Never deleted; a role with existing profiles
    pointing at it (by name, via profiles.role) can't meaningfully vanish."""

    __tablename__ = "roles"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Permission(Base):
    """One row per admin sidebar module (PERMISSION_KEYS above), seeded by
    migration 0043 — never created/deleted through the API, since the set
    of modules is fixed by what's actually built, not admin-editable."""

    __tablename__ = "permissions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    key: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    label: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RolePermission(Base):
    """A grant: this role can see this admin sidebar module. Presence =
    granted; absence = not granted — never a boolean flag that could go
    stale. Sidebar-visibility scope only (see ADMIN_PANEL_BUILD.md Phase 12
    build log) — the backend's require_admin dependency is unaffected by
    this table; it keeps gating purely on profiles.role == 'admin'."""

    __tablename__ = "role_permissions"
    __table_args__ = (UniqueConstraint("role_id", "permission_id", name="uq_role_permission"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    role_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("roles.id", ondelete="CASCADE"), nullable=False)
    permission_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("permissions.id", ondelete="CASCADE"), nullable=False
    )
    granted_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True
    )
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
