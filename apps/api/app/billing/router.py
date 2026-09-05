import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session, selectinload
from starlette.concurrency import run_in_threadpool

from app.auth.models import Profile
from app.billing.models import Payment, Plan
from app.billing.schemas import (
    AdminPaymentResponse,
    BillingStatusResponse,
    CreateOrderRequest,
    CreateOrderResponse,
    PaymentResponse,
    PlanResponse,
    RefundPaymentRequest,
)
from app.billing.service import (
    PaymentNotFoundError,
    PaymentNotRefundableError,
    PlanNotFoundError,
    apply_webhook_event,
    create_order,
    list_active_plans,
    mark_payment_refunded,
    verify_and_parse_webhook,
)
from app.audit.service import log_admin_action
from app.coupons.models import Coupon
from app.coupons.service import CouponError
from app.core.config import get_settings
from app.core.db import get_db
from app.core.pagination import Page, PageParams
from app.core.security import get_current_profile, require_admin, require_role

logger = logging.getLogger("billing")

router = APIRouter(prefix="/billing", tags=["billing"])

# Separate router (own prefix) rather than more routes on `router` above —
# every other admin CRUD module (students, coupons) lives under /admin/...,
# and these are admin-only cross-student views, not part of the
# student-facing /billing surface.
admin_router = APIRouter(prefix="/admin/payments", tags=["payments"])


def _plan_response(plan: Plan) -> PlanResponse:
    return PlanResponse(
        code=plan.code, name=plan.name, price_inr=plan.price_inr, validity_days=plan.validity_days,
        features=plan.features or [],
    )


def _payment_response(payment: Payment) -> PaymentResponse:
    return PaymentResponse(
        id=str(payment.id),
        plan=_plan_response(payment.plan),
        status=payment.status,
        amount_inr=payment.amount_inr,
        confirmation_email_sent_at=payment.confirmation_email_sent_at,
        created_at=payment.created_at,
        updated_at=payment.updated_at,
    )


@router.get("/plans", response_model=list[PlanResponse])
def get_plans(db: Session = Depends(get_db)) -> list[PlanResponse]:
    """Public — pricing is marketing content, shown before signup on
    /onboarding/plans. Purchasing (POST /orders) still requires login."""
    return [_plan_response(p) for p in list_active_plans(db)]


@router.get("/status", response_model=BillingStatusResponse)
def get_billing_status(
    profile: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> BillingStatusResponse:
    """The single source of truth the frontend polls/reads everywhere
    (checkout success screen, My Plan, the access-restricted paywall) —
    never derived from a client-side payment-gateway callback."""
    plan = db.get(Plan, profile.plan_id) if profile.plan_id else None
    return BillingStatusResponse(
        plan_status=profile.plan_status,
        plan=_plan_response(plan) if plan else None,
        plan_started_at=profile.plan_started_at,
        plan_expires_at=profile.plan_expires_at,
    )


@router.get("/payments", response_model=list[PaymentResponse])
def list_payments(
    profile: Profile = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> list[PaymentResponse]:
    payments = (
        db.query(Payment)
        .options(selectinload(Payment.plan))
        .filter_by(student_id=profile.id)
        .order_by(Payment.created_at.desc())
        .all()
    )
    return [_payment_response(p) for p in payments]


@router.post("/orders", response_model=CreateOrderResponse, status_code=201)
def create_order_endpoint(
    body: CreateOrderRequest,
    profile: Profile = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> CreateOrderResponse:
    try:
        payment = create_order(db, profile, body.plan_code, coupon_code=body.coupon_code)
    except PlanNotFoundError as exc:
        raise HTTPException(status_code=404, detail={"code": "plan_not_found", "message": str(exc)}) from exc
    except CouponError as exc:
        raise HTTPException(status_code=422, detail={"code": "invalid_coupon", "message": str(exc)}) from exc

    settings = get_settings()
    return CreateOrderResponse(
        payment_id=str(payment.id),
        gateway_order_id=payment.gateway_order_id,
        amount_inr=payment.amount_inr,
        key_id=settings.razorpay_key_id,
        plan=_plan_response(payment.plan),
    )


@router.post("/webhook", status_code=200)
async def razorpay_webhook(request: Request, db: Session = Depends(get_db)) -> dict:
    """Called by Razorpay's servers, not the browser — no bearer token, no
    session. The HMAC signature (verified inside verify_and_parse_webhook)
    is the only thing standing between an attacker and free access, so a
    bad/missing signature is rejected outright before any DB write.

    `async def` only because `request.body()` needs an event loop to await
    — every FastAPI endpoint elsewhere in this codebase is a plain `def`,
    which FastAPI itself runs off the event loop in a worker thread. This
    one can't be plain `def` (no sync equivalent for reading a streamed
    ASGI body), so apply_webhook_event — synchronous SQLAlchemy commits
    plus a blocking httpx.post to Resend with a 10s timeout — is pushed
    into a thread explicitly instead. Without this, that whole call would
    run directly on the single event loop thread, stalling every other
    concurrent request (timer sync, answer autosave, other webhook
    deliveries) on this worker for the duration of a payment webhook."""
    raw_body = await request.body()
    signature = request.headers.get("X-Razorpay-Signature")

    try:
        event = verify_and_parse_webhook(raw_body, signature)
    except ValueError as exc:
        logger.warning("Rejected webhook: %s", exc)
        raise HTTPException(status_code=400, detail={"code": "invalid_webhook", "message": str(exc)}) from exc

    fully_processed = await run_in_threadpool(apply_webhook_event, db, event)
    if not fully_processed:
        # Activation (if any) already succeeded and is safe — only the
        # confirmation email didn't send. A non-2xx here makes Razorpay
        # redeliver this event later, which apply_webhook_event's own
        # idempotency turns into "retry just the email" (see its docstring).
        raise HTTPException(
            status_code=502,
            detail={"code": "email_pending", "message": "Payment processed; confirmation email will be retried."},
        )
    return {"status": "ok"}


# --- Admin: Payments (Phase 9) — cross-student visibility and manual
# refund-marking only. No live gateway refund call (Payment.refunded_at's
# docstring in app/billing/models.py; Razorpay keys aren't configured here).


def _admin_payment_response(payment: Payment, student: Profile, coupon_code: str | None) -> AdminPaymentResponse:
    return AdminPaymentResponse(
        id=str(payment.id),
        plan=_plan_response(payment.plan),
        status=payment.status,
        amount_inr=payment.amount_inr,
        confirmation_email_sent_at=payment.confirmation_email_sent_at,
        created_at=payment.created_at,
        updated_at=payment.updated_at,
        student_id=str(student.id),
        student_name=student.full_name,
        student_email=student.email,
        coupon_code=coupon_code,
        refunded_at=payment.refunded_at,
        refund_reason=payment.refund_reason,
    )


@admin_router.get("", response_model=Page[AdminPaymentResponse])
def admin_list_payments(
    status: str | None = Query(default=None),
    student_id: uuid.UUID | None = Query(default=None),
    params: PageParams = Depends(),
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Page[AdminPaymentResponse]:
    query = db.query(Payment).options(selectinload(Payment.plan))
    if status is not None:
        query = query.filter(Payment.status == status)
    if student_id is not None:
        query = query.filter(Payment.student_id == student_id)

    total = query.count()
    rows = query.order_by(Payment.created_at.desc()).offset(params.offset).limit(params.page_size).all()

    student_by_id = (
        {p.id: p for p in db.query(Profile).filter(Profile.id.in_([r.student_id for r in rows])).all()}
        if rows
        else {}
    )
    coupon_ids = [r.coupon_id for r in rows if r.coupon_id]
    coupon_code_by_id = (
        {c.id: c.code for c in db.query(Coupon).filter(Coupon.id.in_(coupon_ids)).all()} if coupon_ids else {}
    )
    return Page(
        items=[
            _admin_payment_response(r, student_by_id[r.student_id], coupon_code_by_id.get(r.coupon_id))
            for r in rows
        ],
        total=total, page=params.page, page_size=params.page_size,
    )


@admin_router.post("/{payment_id}/refund", response_model=AdminPaymentResponse)
def admin_refund_payment(
    payment_id: uuid.UUID,
    body: RefundPaymentRequest,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminPaymentResponse:
    try:
        payment = mark_payment_refunded(db, payment_id, body.reason)
    except PaymentNotFoundError as exc:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": str(exc)}) from exc
    except PaymentNotRefundableError as exc:
        raise HTTPException(status_code=422, detail={"code": "not_refundable", "message": str(exc)}) from exc

    log_admin_action(db, admin.id, "payment.refund", "payment", str(payment.id), {"reason": body.reason})
    db.commit()

    student = db.get(Profile, payment.student_id)
    coupon_code = None
    if payment.coupon_id:
        coupon = db.get(Coupon, payment.coupon_id)
        coupon_code = coupon.code if coupon else None
    return _admin_payment_response(payment, student, coupon_code)
