from datetime import datetime

from pydantic import BaseModel, model_validator


class CouponCreate(BaseModel):
    code: str
    discount_type: str
    discount_value: int
    valid_until: datetime | None = None
    usage_limit: int | None = None
    per_student_limit: int = 1
    # A plan *code* (e.g. "premium"), not its internal id — same
    # convention as every other admin/checkout surface that references a
    # plan (POST /billing/orders, PATCH /admin/plans/{code}). Resolved to
    # Coupon.plan_id (a real FK) server-side in app/coupons/router.py.
    plan_code: str | None = None

    @model_validator(mode="after")
    def _validate_discount_value(self) -> "CouponCreate":
        if self.discount_type not in ("percent", "flat"):
            raise ValueError("discount_type must be 'percent' or 'flat'.")
        if self.discount_type == "percent" and not (1 <= self.discount_value <= 100):
            raise ValueError("A percent discount must be between 1 and 100.")
        if self.discount_type == "flat" and self.discount_value < 1:
            raise ValueError("A flat discount must be at least 1.")
        return self


class CouponUpdate(BaseModel):
    valid_until: datetime | None = None
    usage_limit: int | None = None
    per_student_limit: int | None = None
    is_active: bool | None = None


class CouponResponse(BaseModel):
    id: str
    code: str
    discount_type: str
    discount_value: int
    valid_from: datetime
    valid_until: datetime | None
    usage_limit: int | None
    per_student_limit: int
    plan_code: str | None
    is_active: bool
    redemption_count: int
    created_at: datetime
    updated_at: datetime


class CouponRedemptionItem(BaseModel):
    id: str
    student_id: str
    student_name: str
    payment_id: str | None
    redeemed_at: datetime
