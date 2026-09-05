import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Enum, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base

ROLES = ("student", "admin")
CONSENT_STATUSES = ("pending", "verified", "rejected")
# Kept identical to app.questions.models.STANDARDS (same Postgres enum type,
# "academic_standard", reused across both tables) rather than imported, to
# match this codebase's existing convention of duplicating small enum
# tuples per model file (see e.g. JOB_STATUSES vs CLASSIFICATION_JOB_STATUSES)
# rather than a shared-constants module.
STANDARDS = ("11th", "12th", "dropper")


class AuthUser(Base):
    """Minimal stub mapping of Supabase's managed auth.users table — exists
    only so ForeignKey("auth.users.id") can resolve during ORM relationship
    configuration. Never created/altered by our migrations (Supabase owns
    this table); Alembic autogeneration must keep excluding schema="auth".
    """

    __tablename__ = "users"
    __table_args__ = {"schema": "auth"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)


class Profile(Base):
    """Extends Supabase's auth.users with app-specific fields.

    date_of_birth / is_minor are nullable at the schema level: they only
    apply to the Student consent gate (see PRD.md). Admin accounts, created
    via scripts/create_admin.py rather than public signup, never populate
    them — a fabricated DOB for a staff account would be worse than a null.
    """

    __tablename__ = "profiles"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("auth.users.id", ondelete="CASCADE"), primary_key=True
    )
    email: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    full_name: Mapped[str] = mapped_column(String, nullable=False)
    role: Mapped[str] = mapped_column(Enum(*ROLES, name="role"), nullable=False, default="student")
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_minor: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    # Nullable: existing students have none; collected going forward at
    # onboarding, admin-backfillable for the rest (QUESTION-BANK-PIPELINE-
    # PLAN.md Phase 1/2 decisions). Prerequisite for standard-partitioned
    # test generation to filter by anything — a null value here means the
    # student is not yet eligible for a standard-scoped test until set.
    standard: Mapped[str | None] = mapped_column(Enum(*STANDARDS, name="academic_standard"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # Phase 4 (ADMIN_PANEL_BUILD.md): general account-disable gate, enforced
    # in app/core/security.py's get_current_profile — never just hidden in
    # the UI. Reused as-is for Admin Users in Phase 12, not a second flag.
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # SET NULL: a batch being deactivated must never block a student's own
    # account, and a student not yet assigned to one is a normal state.
    batch_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("batches.id", ondelete="SET NULL"), nullable=True
    )

    # Purely cosmetic student preferences (paper theme / font size) plus the
    # exam-target year used for analytics/AIR-scaling context — null means
    # "use the frontend's own default", never enforced server-side.
    target_exam_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    theme_preference: Mapped[str | None] = mapped_column(
        Enum("standard", "high-contrast", name="theme_preference"), nullable=True
    )
    font_size_preference: Mapped[str | None] = mapped_column(
        Enum("standard", "large", name="font_size_preference"), nullable=True
    )

    # MSG91 OTP verification. phone is nullable/unrestricted until verified;
    # a partial unique index (see migration 0018) only enforces uniqueness
    # once phone_verified is true, so a student can retry a typo'd number
    # freely without colliding with another account's in-progress attempt.
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    phone_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    phone_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Phase 3: payment/activation state. Deliberately 4 states, not the 3
    # payments.status has — "pending" here means "an order is in flight,
    # webhook not received yet" (distinct from "never purchased"), while a
    # *failed* payment never changes this field at all (see
    # app/billing/service.py) — the payments ledger already records the
    # failed attempt, and a student who's currently active shouldn't lose
    # access just because a later renewal attempt failed partway through.
    # "expired" is applied lazily (app/core/security.py's
    # get_current_profile) the first time anything reads a profile whose
    # plan_expires_at has passed, rather than needing a cron job.
    plan_status: Mapped[str] = mapped_column(
        Enum("none", "pending", "active", "expired", name="profile_plan_status"),
        nullable=False,
        default="none",
    )
    plan_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("plans.id", ondelete="SET NULL"), nullable=True
    )
    plan_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    plan_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Points at the payment that granted the *current* active plan — lets
    # the confirmation email (Phase 4) and admin tooling find the receipt
    # without guessing which of a student's payments rows is the live one.
    active_payment_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("payments.id", ondelete="SET NULL"), nullable=True
    )

    consent_record: Mapped["ConsentRecord | None"] = relationship(
        back_populates="student", uselist=False, cascade="all, delete-orphan"
    )


class ConsentRecord(Base):
    """Parental-consent gate: token-based email-link verification.

    token_hash is a SHA-256 hash of the token embedded in the emailed
    link — never the raw token — so a DB read alone can't be used to
    forge a verification (app/auth/consent.py). No email-sending
    provider is wired up yet (see Memory.md): Admin generates the link
    from /admin/consent-review and relays it manually until one is.
    """

    __tablename__ = "consent_records"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    status: Mapped[str] = mapped_column(
        Enum(*CONSENT_STATUSES, name="consent_status"), nullable=False, default="pending"
    )
    method: Mapped[str | None] = mapped_column(String, nullable=True)
    parent_email: Mapped[str | None] = mapped_column(String, nullable=True)
    token_hash: Mapped[str | None] = mapped_column(String, nullable=True, unique=True)
    token_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    student: Mapped["Profile"] = relationship(back_populates="consent_record")


class PhoneVerificationAttempt(Base):
    """Append-only ledger of every phone-verification attempt (success or
    failure) against MSG91's widget. Insert-only, queried by profile_id +
    created_at to enforce a resend/attempt rate-limit window in
    app/auth/router.py — rows are never edited or deleted, matching this
    project's other audit-ledger tables. Never stores an OTP or the raw
    MSG91 access-token, only the outcome.
    """

    __tablename__ = "phone_verification_attempts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    success: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
