import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base

PAYMENT_STATUSES = ("pending", "successful", "failed")


class Plan(Base):
    """Server-authoritative pricing (Phase 3's minimum viable version of
    what Phase-Prompts.md's Phase 5 will make fully admin-editable). Exists
    now, not later, because Phase 3 can't validate a Razorpay order amount
    against a price the client sent — the server has to already know the
    real price, or "no hardcoded pricing in the payment flow" and "never
    trust the frontend for payment amounts" are both violated at once.

    `is_active` retires a plan from new purchases without touching
    `payments` rows that already reference it — a plan's price/name must
    never retroactively change what a past receipt says.
    """

    __tablename__ = "plans"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    price_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    validity_days: Mapped[int] = mapped_column(Integer, nullable=False)
    features: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Payment(Base):
    """One row per payment attempt — an append-mostly ledger, same
    "never edited/deleted, audit trail" convention as
    phone_verification_attempts. `amount_inr` snapshots what was actually
    charged at order-creation time, independent of `plans.price_inr`
    possibly changing later — a receipt must never silently reprice itself.

    Only a verified Razorpay webhook (app/billing/service.py) ever flips
    `status` to "successful"/"failed" — never the frontend's own
    post-checkout callback, per Rules.md ("server is the source of truth").
    """

    __tablename__ = "payments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    plan_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("plans.id", ondelete="RESTRICT"), nullable=False
    )
    gateway: Mapped[str] = mapped_column(String(30), nullable=False, default="razorpay")
    gateway_order_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    gateway_payment_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(Enum(*PAYMENT_STATUSES, name="payment_status"), nullable=False, default="pending")
    amount_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    # Phase 4: independent of `status` on purpose — a webhook retry must be
    # able to retry *just* the email without re-running activation (see
    # apply_webhook_event). Null means "not sent yet" (either never
    # attempted, or attempted and failed) — never cleared once set, so this
    # doubles as the audit answer to "was the confirmation email sent."
    confirmation_email_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Phase 9 (ADMIN_PANEL_BUILD.md): which coupon (if any) discounted this
    # order — amount_inr above already reflects the discount; this is
    # provenance only. SET NULL, not RESTRICT: a coupon being deactivated
    # must never block or corrupt an existing payment record.
    coupon_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("coupons.id", ondelete="SET NULL"), nullable=True
    )
    # Admin-recorded marker only — this build never calls a live gateway
    # refund API (Razorpay keys aren't configured in this environment;
    # confirmed with the user). A real refund integration is a distinct,
    # separate change for whenever real keys exist.
    refunded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    refund_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    plan: Mapped["Plan"] = relationship()
