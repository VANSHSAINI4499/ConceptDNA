import json
import logging
import uuid
from datetime import datetime, timedelta, timezone

import razorpay
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.auth.models import Profile
from app.billing.models import Payment, Plan
from app.core.config import get_settings
from app.services.email import EmailError, send_email

logger = logging.getLogger("billing")


class PlanNotFoundError(Exception):
    pass


class PaymentNotFoundError(Exception):
    pass


class PaymentNotRefundableError(Exception):
    pass


def _client() -> razorpay.Client:
    settings = get_settings()
    settings.require("razorpay_key_id", "razorpay_key_secret")
    return razorpay.Client(auth=(settings.razorpay_key_id, settings.razorpay_key_secret))


def list_active_plans(db: Session) -> list[Plan]:
    return db.query(Plan).filter_by(is_active=True).order_by(Plan.price_inr).all()


def get_active_plan_by_code(db: Session, code: str) -> Plan:
    plan = db.query(Plan).filter_by(code=code, is_active=True).one_or_none()
    if plan is None:
        raise PlanNotFoundError(f"No active plan with code {code!r}.")
    return plan


# --- Phase 5: pricing architecture (admin-only management, no UI yet — see
# Phase-Prompts.md's "no need for a full admin UI unless one already
# exists"). Deliberately just CRUD over `plans`, reusing the same table
# Phase 3 already built — nothing here is a new pricing "system," just the
# operational way to actually use the flexible one that already exists
# without hand-editing the database or re-running scripts/seed_plans.py.


def list_all_plans(db: Session) -> list[Plan]:
    """Unlike list_active_plans, includes retired (is_active=False) plans —
    an Admin managing pricing needs to see those too, students never do."""
    return db.query(Plan).order_by(Plan.price_inr).all()


def get_plan_by_code(db: Session, code: str) -> Plan:
    plan = db.query(Plan).filter_by(code=code).one_or_none()
    if plan is None:
        raise PlanNotFoundError(f"No plan with code {code!r}.")
    return plan


class DuplicatePlanCodeError(Exception):
    pass


def create_plan(
    db: Session, *, code: str, name: str, price_inr: int, validity_days: int, features: list[str]
) -> Plan:
    if db.query(Plan).filter_by(code=code).one_or_none() is not None:
        raise DuplicatePlanCodeError(f"A plan with code {code!r} already exists.")
    plan = Plan(code=code, name=name, price_inr=price_inr, validity_days=validity_days, features=features)
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return plan


def update_plan(
    db: Session,
    code: str,
    *,
    name: str | None = None,
    price_inr: int | None = None,
    validity_days: int | None = None,
    features: list[str] | None = None,
    is_active: bool | None = None,
) -> Plan:
    """Editing price/name/validity/features here never touches past
    payments — `payments.amount_inr` already snapshots what was actually
    charged at the time (app/billing/models.py), so a price change here
    only affects purchases made after it. Deactivating a plan
    (is_active=False) retires it from the storefront and from
    POST /billing/orders without deleting it — existing students who
    already bought it keep their access untouched (their profiles.plan_id
    still points at it; nothing here reads is_active for an existing
    student's own access check)."""
    plan = get_plan_by_code(db, code)
    if name is not None:
        plan.name = name
    if price_inr is not None:
        plan.price_inr = price_inr
    if validity_days is not None:
        plan.validity_days = validity_days
    if features is not None:
        plan.features = features
    if is_active is not None:
        plan.is_active = is_active
    db.commit()
    db.refresh(plan)
    return plan


def create_order(db: Session, student: Profile, plan_code: str, coupon_code: str | None = None) -> Payment:
    """Creates a Razorpay Order and a matching `pending` Payment row.

    The amount charged always comes from `plans.price_inr`, looked up here
    server-side — never from anything the client sends — so a tampered
    request can't buy a plan below its real price. A coupon (Phase 9,
    ADMIN_PANEL_BUILD.md) can only ever *reduce* that server-known price,
    computed here after full server-side validation
    (app/coupons/service.py) — never a client-supplied discount amount.
    """
    plan = get_active_plan_by_code(db, plan_code)

    amount_inr = plan.price_inr
    coupon = None
    if coupon_code:
        # Imported here, not at module level: app.coupons.service ->
        # app.billing.models is a one-way dependency (coupons depend on
        # billing's Plan), so importing it at billing/service.py's top
        # would be circular.
        from app.coupons.service import apply_discount, validate_coupon

        coupon = validate_coupon(db, coupon_code, student.id, plan)
        amount_inr = apply_discount(plan.price_inr, coupon)

    client = _client()
    order = client.order.create(
        data={
            "amount": amount_inr * 100,  # Razorpay wants paise, not rupees
            "currency": "INR",
            "notes": {"student_id": str(student.id), "plan_code": plan.code},
        }
    )

    payment = Payment(
        student_id=student.id,
        plan_id=plan.id,
        gateway_order_id=order["id"],
        amount_inr=amount_inr,
        status="pending",
        coupon_id=coupon.id if coupon else None,
    )
    db.add(payment)
    db.flush()

    if coupon:
        from app.coupons.service import record_redemption

        record_redemption(db, coupon, student.id, payment.id)

    # Never downgrade an already-active student to "pending" just because
    # they opened a new checkout (e.g. an early renewal/upgrade) — that
    # would lock out someone who is currently paid and in good standing.
    if student.plan_status != "active":
        student.plan_status = "pending"

    db.commit()
    db.refresh(payment)
    return payment


def mark_payment_refunded(db: Session, payment_id: uuid.UUID, reason: str) -> Payment:
    """Admin-recorded marker only (see Payment.refunded_at's docstring in
    app/billing/models.py) — never calls Razorpay's refund API. Only a
    `successful` payment can be marked this way, and only once; the actual
    money movement, if any, happens outside this system and is reason this
    exists as a record, not an action with a side effect."""
    payment = db.get(Payment, payment_id)
    if payment is None:
        raise PaymentNotFoundError("No such payment.")
    if payment.status != "successful":
        raise PaymentNotRefundableError("Only a successful payment can be marked refunded.")
    if payment.refunded_at is not None:
        raise PaymentNotRefundableError("This payment is already marked refunded.")

    payment.refunded_at = datetime.now(timezone.utc)
    payment.refund_reason = reason
    db.commit()
    db.refresh(payment)
    return payment


def _activate_plan(db: Session, payment: Payment) -> Profile:
    student = db.get(Profile, payment.student_id)
    plan = payment.plan
    now = datetime.now(timezone.utc)

    # A renewal made while an existing plan is still active extends from
    # the current expiry, not from "now" — paying early must never shorten
    # time already paid for. A lapsed or first-time purchase starts fresh.
    still_active = (
        student.plan_status == "active" and student.plan_expires_at and student.plan_expires_at > now
    )
    base_expiry = student.plan_expires_at if still_active else now

    student.plan_status = "active"
    student.plan_id = plan.id
    student.plan_started_at = now
    student.plan_expires_at = base_expiry + timedelta(days=plan.validity_days)
    student.active_payment_id = payment.id
    return student


def _format_date(dt: datetime) -> str:
    return dt.strftime("%d %B %Y")


def _send_enrollment_confirmation_email(student: Profile, payment: Payment) -> None:
    """Phase 4: the automated confirmation email, containing every field
    Phase-Prompts.md's Phase 4 requires — student name, plan name, start
    date, end date, access info, and a login/dashboard link. Raises
    EmailError on any failure; the caller (apply_webhook_event) decides
    what that means for the webhook response, never this function."""
    settings = get_settings()
    plan = payment.plan
    dashboard_url = f"{settings.frontend_base_url}/login"

    html = f"""
    <div style="font-family: -apple-system, Segoe UI, Roboto, sans-serif; max-width: 480px; margin: 0 auto; color: #14182B;">
      <h2 style="margin-bottom: 4px;">Welcome to ConceptDNA, {student.full_name}!</h2>
      <p>Your enrollment is confirmed. Here are your plan details:</p>
      <table style="width: 100%; border-collapse: collapse; margin: 16px 0;">
        <tr><td style="padding: 6px 0; color: #6B6F80;">Plan</td><td style="padding: 6px 0; text-align: right;"><strong>{plan.name}</strong></td></tr>
        <tr><td style="padding: 6px 0; color: #6B6F80;">Start date</td><td style="padding: 6px 0; text-align: right;">{_format_date(student.plan_started_at)}</td></tr>
        <tr><td style="padding: 6px 0; color: #6B6F80;">Valid until</td><td style="padding: 6px 0; text-align: right;">{_format_date(student.plan_expires_at)}</td></tr>
        <tr><td style="padding: 6px 0; color: #6B6F80;">Amount paid</td><td style="padding: 6px 0; text-align: right;">₹{payment.amount_inr}</td></tr>
      </table>
      <p>You now have full access to your dashboard, tests, and performance reports for the duration above.</p>
      <p style="margin-top: 24px;">
        <a href="{dashboard_url}" style="background: #17A398; color: white; padding: 10px 20px; border-radius: 6px; text-decoration: none; font-weight: 600;">
          Log in to your dashboard →
        </a>
      </p>
      <p style="margin-top: 24px; color: #6B6F80; font-size: 12px;">Log in with the email address you signed up with: {student.email}</p>
    </div>
    """
    send_email(to=student.email, subject=f"You're enrolled in ConceptDNA {plan.name}", html=html)


def verify_and_parse_webhook(raw_body: bytes, signature: str | None) -> dict:
    """Verifies the Razorpay webhook's HMAC signature against the raw body
    before trusting a single byte of it — the only thing that's allowed to
    mark a payment "successful" (Rules.md: server is the source of truth,
    and this is the one endpoint an attacker could otherwise call directly
    with a forged "captured" payload to grant themselves free access)."""
    settings = get_settings()
    settings.require("razorpay_webhook_secret")
    if not signature:
        raise ValueError("Missing webhook signature header.")

    client = razorpay.Client(auth=("", ""))
    try:
        client.utility.verify_webhook_signature(
            raw_body.decode("utf-8"), signature, settings.razorpay_webhook_secret
        )
    except razorpay.errors.SignatureVerificationError as exc:
        raise ValueError("Invalid webhook signature.") from exc

    return json.loads(raw_body)


def apply_webhook_event(db: Session, event: dict) -> bool:
    """Returns True when this event is fully handled (router returns 2xx to
    Razorpay). Returns False only for the one case that's safe to leave
    half-done and worth retrying: activation succeeded but the confirmation
    email didn't send — the router then returns a non-2xx so Razorpay
    redelivers the same event later. That redelivery is still fully
    idempotent: payment.status is already "successful" so activation is
    skipped, and only the still-null confirmation_email_sent_at gets
    retried. No new queue/infra needed — Razorpay's own webhook retry
    schedule doubles as the retry mechanism for email delivery.
    """
    event_type = event.get("event")
    payment_entity = event.get("payload", {}).get("payment", {}).get("entity", {})
    order_id = payment_entity.get("order_id")
    if not order_id:
        return True  # not an order-linked payment event (e.g. refund/dispute) — out of scope

    payment = db.query(Payment).filter_by(gateway_order_id=order_id).one_or_none()
    if payment is None:
        logger.warning("Webhook for unknown gateway_order_id=%s (event=%s)", order_id, event_type)
        return True

    if event_type == "payment.captured":
        # Atomic conditional UPDATE, not read-then-write — mirrors
        # finalize_attempt's race-safety pattern (app/tests/service.py).
        # Razorpay redelivers webhooks (documented behavior, and this
        # function's own retry-via-non-2xx design below relies on it), so
        # two deliveries for the same event can arrive close enough
        # together that a plain `if payment.status != "successful":` check
        # lets both pass before either commits — double-extending
        # plan_expires_at and, without the same guard below, sending two
        # confirmation emails. Rules.md: "never produce duplicate
        # enrollment or duplicate emails."
        activation_outcome = db.execute(
            update(Payment)
            .where(Payment.id == payment.id, Payment.status != "successful")
            .values(status="successful", gateway_payment_id=payment_entity.get("id"))
        )
        if activation_outcome.rowcount == 1:
            _activate_plan(db, payment)
        db.commit()

        # Same atomic-claim pattern for the email: only the one request
        # whose UPDATE actually flips confirmation_email_sent_at from NULL
        # is allowed to send it. A failed send releases the claim (reset
        # to NULL) so the next redelivery can retry — same idempotency
        # contract as before, just race-safe now.
        claimed_at = datetime.now(timezone.utc)
        claim_outcome = db.execute(
            update(Payment)
            .where(Payment.id == payment.id, Payment.confirmation_email_sent_at.is_(None))
            .values(confirmation_email_sent_at=claimed_at)
        )
        db.commit()
        if claim_outcome.rowcount == 0:
            return True  # already sent, or another concurrent request just claimed it

        student = db.get(Profile, payment.student_id)
        try:
            _send_enrollment_confirmation_email(student, payment)
        except EmailError:
            logger.warning("Confirmation email pending retry for payment %s", payment.id)
            db.execute(
                update(Payment)
                .where(Payment.id == payment.id, Payment.confirmation_email_sent_at == claimed_at)
                .values(confirmation_email_sent_at=None)
            )
            db.commit()
            return False
        return True

    elif event_type == "payment.failed":
        outcome = db.execute(
            update(Payment)
            .where(Payment.id == payment.id, Payment.status == "pending")
            .values(status="failed", gateway_payment_id=payment_entity.get("id"))
        )
        if outcome.rowcount == 0:
            db.commit()
            return True
        student = db.get(Profile, payment.student_id)
        # Only clear back to "none" if *this* pending order was what put
        # them in "pending" — never touch an already-active student just
        # because some other/later order failed.
        if student.plan_status == "pending":
            student.plan_status = "none"
        db.commit()
        return True

    # Other event types (refunds, disputes, subscription events, ...) are
    # intentionally ignored — out of scope (Pending/Successful/Failed/
    # Expired only).
    return True
