import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.audit.service import log_admin_action
from app.auth.models import Profile
from app.billing.models import Plan
from app.core.db import get_db
from app.core.pagination import Page, PageParams
from app.core.security import require_admin
from app.coupons.models import Coupon, CouponRedemption
from app.coupons.schemas import CouponCreate, CouponRedemptionItem, CouponResponse, CouponUpdate

router = APIRouter(prefix="/admin/coupons", tags=["coupons"])


def _coupon_response(c: Coupon, redemption_count: int, plan_code: str | None) -> CouponResponse:
    return CouponResponse(
        id=str(c.id), code=c.code, discount_type=c.discount_type, discount_value=c.discount_value,
        valid_from=c.valid_from, valid_until=c.valid_until, usage_limit=c.usage_limit,
        per_student_limit=c.per_student_limit, plan_code=plan_code,
        is_active=c.is_active, redemption_count=redemption_count, created_at=c.created_at, updated_at=c.updated_at,
    )


@router.get("", response_model=Page[CouponResponse])
def list_coupons(
    is_active: bool | None = Query(default=None),
    params: PageParams = Depends(),
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Page[CouponResponse]:
    query = db.query(Coupon)
    if is_active is not None:
        query = query.filter(Coupon.is_active == is_active)
    total = query.count()
    rows = query.order_by(Coupon.created_at.desc()).offset(params.offset).limit(params.page_size).all()

    counts = (
        dict(
            db.query(CouponRedemption.coupon_id, func.count(CouponRedemption.id))
            .filter(CouponRedemption.coupon_id.in_([c.id for c in rows]))
            .group_by(CouponRedemption.coupon_id)
            .all()
        )
        if rows
        else {}
    )
    plan_ids = [c.plan_id for c in rows if c.plan_id]
    plan_code_by_id = (
        {p.id: p.code for p in db.query(Plan).filter(Plan.id.in_(plan_ids)).all()} if plan_ids else {}
    )
    return Page(
        items=[_coupon_response(c, counts.get(c.id, 0), plan_code_by_id.get(c.plan_id)) for c in rows],
        total=total, page=params.page, page_size=params.page_size,
    )


@router.post("", response_model=CouponResponse, status_code=201)
def create_coupon(
    body: CouponCreate,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CouponResponse:
    if db.query(Coupon).filter(Coupon.code == body.code).one_or_none() is not None:
        raise HTTPException(
            status_code=422, detail={"code": "duplicate_code", "message": "A coupon with this code already exists."}
        )

    plan = None
    if body.plan_code is not None:
        plan = db.query(Plan).filter(Plan.code == body.plan_code).one_or_none()
        if plan is None:
            raise HTTPException(status_code=422, detail={"code": "invalid_plan", "message": "No such plan."})

    coupon = Coupon(
        code=body.code, discount_type=body.discount_type, discount_value=body.discount_value,
        valid_until=body.valid_until, usage_limit=body.usage_limit, per_student_limit=body.per_student_limit,
        plan_id=plan.id if plan else None, created_by=admin.id,
    )
    db.add(coupon)
    db.flush()
    log_admin_action(db, admin.id, "coupon.create", "coupon", str(coupon.id), {"code": coupon.code})
    db.commit()
    db.refresh(coupon)
    return _coupon_response(coupon, 0, plan.code if plan else None)


@router.patch("/{coupon_id}", response_model=CouponResponse)
def update_coupon(
    coupon_id: uuid.UUID,
    body: CouponUpdate,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> CouponResponse:
    """Deactivating (is_active=False) is how a coupon is retired — never
    deleted, since past redemptions must keep referencing a real row."""
    coupon = db.get(Coupon, coupon_id)
    if coupon is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such coupon."})

    if body.valid_until is not None:
        coupon.valid_until = body.valid_until
    if body.usage_limit is not None:
        coupon.usage_limit = body.usage_limit
    if body.per_student_limit is not None:
        coupon.per_student_limit = body.per_student_limit
    if body.is_active is not None:
        coupon.is_active = body.is_active
        log_admin_action(
            db, admin.id, "coupon.activate" if body.is_active else "coupon.deactivate", "coupon", str(coupon.id),
        )
    else:
        log_admin_action(db, admin.id, "coupon.update", "coupon", str(coupon.id))

    db.commit()
    db.refresh(coupon)
    redemption_count = db.query(CouponRedemption).filter(CouponRedemption.coupon_id == coupon.id).count()
    plan = db.get(Plan, coupon.plan_id) if coupon.plan_id else None
    return _coupon_response(coupon, redemption_count, plan.code if plan else None)


@router.get("/{coupon_id}/redemptions", response_model=Page[CouponRedemptionItem])
def list_coupon_redemptions(
    coupon_id: uuid.UUID,
    params: PageParams = Depends(),
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Page[CouponRedemptionItem]:
    if db.get(Coupon, coupon_id) is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such coupon."})

    query = db.query(CouponRedemption).filter(CouponRedemption.coupon_id == coupon_id)
    total = query.count()
    rows = (
        query.order_by(CouponRedemption.redeemed_at.desc()).offset(params.offset).limit(params.page_size).all()
    )
    student_name_by_id = (
        {
            p.id: p.full_name
            for p in db.query(Profile).filter(Profile.id.in_([r.student_id for r in rows])).all()
        }
        if rows
        else {}
    )
    return Page(
        items=[
            CouponRedemptionItem(
                id=str(r.id), student_id=str(r.student_id),
                student_name=student_name_by_id.get(r.student_id, "Unknown"),
                payment_id=str(r.payment_id) if r.payment_id else None, redeemed_at=r.redeemed_at,
            )
            for r in rows
        ],
        total=total, page=params.page, page_size=params.page_size,
    )
