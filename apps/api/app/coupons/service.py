import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.billing.models import Plan
from app.coupons.models import Coupon, CouponRedemption


class CouponError(Exception):
    """Raised with a human-readable reason — every branch below is a real,
    named rejection case, never a bare 'invalid coupon'."""


def validate_coupon(db: Session, code: str, student_id: uuid.UUID, plan: Plan) -> Coupon:
    """Server-side validation only — the one place a coupon is ever checked
    before it's allowed to change a price. Raises CouponError with a
    specific reason on any failure; never silently ignores an invalid code."""
    coupon = db.query(Coupon).filter(Coupon.code == code).one_or_none()
    if coupon is None:
        raise CouponError("No such coupon code.")
    if not coupon.is_active:
        raise CouponError("This coupon is no longer active.")

    now = datetime.now(timezone.utc)
    if coupon.valid_from > now:
        raise CouponError("This coupon isn't valid yet.")
    if coupon.valid_until is not None and coupon.valid_until < now:
        raise CouponError("This coupon has expired.")
    if coupon.plan_id is not None and coupon.plan_id != plan.id:
        raise CouponError(f"This coupon doesn't apply to the {plan.name} plan.")

    if coupon.usage_limit is not None:
        total_redemptions = db.query(CouponRedemption).filter(CouponRedemption.coupon_id == coupon.id).count()
        if total_redemptions >= coupon.usage_limit:
            raise CouponError("This coupon has reached its usage limit.")

    student_redemptions = (
        db.query(CouponRedemption)
        .filter(CouponRedemption.coupon_id == coupon.id, CouponRedemption.student_id == student_id)
        .count()
    )
    if student_redemptions >= coupon.per_student_limit:
        raise CouponError("You've already used this coupon the maximum number of times.")

    return coupon


def apply_discount(amount_inr: int, coupon: Coupon) -> int:
    """Never negative, never more than the original amount."""
    if coupon.discount_type == "percent":
        discounted = amount_inr - (amount_inr * coupon.discount_value) // 100
    else:
        discounted = amount_inr - coupon.discount_value
    return max(0, min(amount_inr, discounted))


def record_redemption(
    db: Session, coupon: Coupon, student_id: uuid.UUID, payment_id: uuid.UUID | None = None
) -> CouponRedemption:
    redemption = CouponRedemption(id=uuid.uuid4(), coupon_id=coupon.id, student_id=student_id, payment_id=payment_id)
    db.add(redemption)
    return redemption
