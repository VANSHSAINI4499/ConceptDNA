from datetime import datetime

from pydantic import BaseModel, Field


class PlanResponse(BaseModel):
    code: str
    name: str
    price_inr: int
    validity_days: int
    features: list[str]


class AdminPlanResponse(PlanResponse):
    is_active: bool


class CreatePlanRequest(BaseModel):
    # Lowercase/digits/hyphen/underscore only — this is a URL-safe,
    # human-typed identifier (used in POST /billing/orders, checkout links),
    # not a display name.
    code: str = Field(min_length=1, max_length=50, pattern=r"^[a-z0-9_-]+$")
    name: str = Field(min_length=1, max_length=100)
    price_inr: int = Field(gt=0)
    validity_days: int = Field(gt=0)
    features: list[str] = Field(default_factory=list)


class UpdatePlanRequest(BaseModel):
    # All optional — a partial update. Unset fields are left untouched by
    # app/billing/service.py's update_plan.
    name: str | None = Field(default=None, min_length=1, max_length=100)
    price_inr: int | None = Field(default=None, gt=0)
    validity_days: int | None = Field(default=None, gt=0)
    features: list[str] | None = None
    is_active: bool | None = None


class CreateOrderRequest(BaseModel):
    plan_code: str
    coupon_code: str | None = None


class CreateOrderResponse(BaseModel):
    payment_id: str
    gateway_order_id: str
    amount_inr: int
    currency: str = "INR"
    key_id: str
    plan: PlanResponse


class PaymentResponse(BaseModel):
    id: str
    plan: PlanResponse
    status: str
    amount_inr: int
    confirmation_email_sent_at: datetime | None
    created_at: datetime
    updated_at: datetime


class BillingStatusResponse(BaseModel):
    plan_status: str
    plan: PlanResponse | None
    plan_started_at: datetime | None
    plan_expires_at: datetime | None


class AdminPaymentResponse(PaymentResponse):
    student_id: str
    student_name: str
    student_email: str
    coupon_code: str | None
    refunded_at: datetime | None
    refund_reason: str | None


class RefundPaymentRequest(BaseModel):
    reason: str = Field(min_length=1)
