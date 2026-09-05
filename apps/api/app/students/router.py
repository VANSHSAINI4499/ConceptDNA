import statistics
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, selectinload
from supabase import create_client

from app.audit.service import log_admin_action
from app.auth.models import Profile
from app.billing.models import Plan
from app.billing.service import PlanNotFoundError, get_active_plan_by_code
from app.core.config import get_settings
from app.core.db import get_db
from app.core.pagination import Page, PageParams
from app.core.security import require_admin
from app.students.models import Batch
from app.students.schemas import (
    BatchCreate,
    BatchResponse,
    BatchUpdate,
    BulkAssignBatchRequest,
    BulkAssignBatchResponse,
    CancelSubscriptionRequest,
    ExtendSubscriptionRequest,
    GrantSubscriptionRequest,
    ResetPasswordResponse,
    StudentAttemptSummary,
    StudentDetailResponse,
    StudentListItem,
    StudentUpdate,
    SubscriptionActionResponse,
)
from app.tests.models import Attempt

router = APIRouter(prefix="/admin", tags=["students"])


def _student_list_item(
    p: Profile, batch_name_by_id: dict[uuid.UUID, str], plan_name_by_id: dict[uuid.UUID, str]
) -> StudentListItem:
    return StudentListItem(
        id=str(p.id), full_name=p.full_name, email=p.email, is_active=p.is_active, standard=p.standard,
        batch_id=str(p.batch_id) if p.batch_id else None,
        batch_name=batch_name_by_id.get(p.batch_id) if p.batch_id else None,
        plan_status=p.plan_status,
        plan_name=plan_name_by_id.get(p.plan_id) if p.plan_id else None,
        plan_expires_at=p.plan_expires_at,
        consent_status=p.consent_record.status if p.consent_record else None,
        created_at=p.created_at,
    )


def _lookup_maps(db: Session, profiles: list[Profile]) -> tuple[dict, dict]:
    batch_ids = {p.batch_id for p in profiles if p.batch_id}
    plan_ids = {p.plan_id for p in profiles if p.plan_id}
    batch_name_by_id = {b.id: b.name for b in db.query(Batch).filter(Batch.id.in_(batch_ids)).all()} if batch_ids else {}
    plan_name_by_id = {p.id: p.name for p in db.query(Plan).filter(Plan.id.in_(plan_ids)).all()} if plan_ids else {}
    return batch_name_by_id, plan_name_by_id


# --- Students ---


@router.get("/students", response_model=Page[StudentListItem])
def list_students(
    search: str | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    batch_id: uuid.UUID | None = Query(default=None),
    plan_status: str | None = Query(default=None),
    params: PageParams = Depends(),
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Page[StudentListItem]:
    query = db.query(Profile).options(selectinload(Profile.consent_record)).filter(Profile.role == "student")
    if search is not None:
        like = f"%{search}%"
        query = query.filter(or_(Profile.full_name.ilike(like), Profile.email.ilike(like)))
    if is_active is not None:
        query = query.filter(Profile.is_active == is_active)
    if batch_id is not None:
        query = query.filter(Profile.batch_id == batch_id)
    if plan_status is not None:
        query = query.filter(Profile.plan_status == plan_status)

    total = query.count()
    rows = query.order_by(Profile.created_at.desc()).offset(params.offset).limit(params.page_size).all()
    batch_name_by_id, plan_name_by_id = _lookup_maps(db, rows)
    return Page(
        items=[_student_list_item(p, batch_name_by_id, plan_name_by_id) for p in rows],
        total=total, page=params.page, page_size=params.page_size,
    )


@router.get("/students/{student_id}", response_model=StudentDetailResponse)
def get_student(
    student_id: uuid.UUID,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> StudentDetailResponse:
    profile = (
        db.query(Profile)
        .options(selectinload(Profile.consent_record))
        .filter(Profile.id == student_id)
        .one_or_none()
    )
    if profile is None or profile.role != "student":
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such student."})

    batch_name_by_id, plan_name_by_id = _lookup_maps(db, [profile])
    attempts = (
        db.query(Attempt)
        .options(selectinload(Attempt.test))
        .filter(Attempt.student_id == profile.id)
        .order_by(Attempt.started_at.desc())
        .all()
    )
    submitted = [a for a in attempts if a.status == "submitted"]
    scores = [float(a.score) for a in submitted if a.score is not None]

    base = _student_list_item(profile, batch_name_by_id, plan_name_by_id)
    return StudentDetailResponse(
        **base.model_dump(),
        date_of_birth=profile.date_of_birth,
        is_minor=profile.is_minor,
        phone=profile.phone,
        phone_verified=profile.phone_verified,
        total_attempts=len(attempts),
        submitted_attempts=len(submitted),
        average_score=statistics.fmean(scores) if scores else None,
        last_attempt_at=attempts[0].started_at if attempts else None,
        recent_attempts=[
            StudentAttemptSummary(
                id=str(a.id), test_type=a.test.test_type, status=a.status,
                score=float(a.score) if a.score is not None else None, submitted_at=a.submitted_at,
            )
            for a in attempts[:10]
        ],
    )


@router.patch("/students/{student_id}", response_model=StudentListItem)
def update_student(
    student_id: uuid.UUID,
    body: StudentUpdate,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> StudentListItem:
    profile = db.get(Profile, student_id)
    if profile is None or profile.role != "student":
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such student."})

    if body.is_active is not None:
        profile.is_active = body.is_active
        log_admin_action(
            db, admin.id, "student.activate" if body.is_active else "student.deactivate",
            "profile", str(profile.id),
        )
    if body.clear_batch:
        profile.batch_id = None
        log_admin_action(db, admin.id, "student.unassign_batch", "profile", str(profile.id))
    elif body.batch_id is not None:
        batch = db.get(Batch, uuid.UUID(body.batch_id))
        if batch is None:
            raise HTTPException(
                status_code=422, detail={"code": "invalid_batch", "message": "No such batch.", "field": "batch_id"}
            )
        profile.batch_id = batch.id
        log_admin_action(db, admin.id, "student.assign_batch", "profile", str(profile.id), {"batch_id": str(batch.id)})

    db.commit()
    db.refresh(profile)
    batch_name_by_id, plan_name_by_id = _lookup_maps(db, [profile])
    return _student_list_item(profile, batch_name_by_id, plan_name_by_id)


@router.post("/students/{student_id}/reset-password", response_model=ResetPasswordResponse)
def reset_student_password(
    student_id: uuid.UUID,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ResetPasswordResponse:
    """Generates a Supabase recovery link for admin to relay to the student
    by hand — same "no automated send yet" convention as consent's
    resend_consent_link (app/admin/router.py)."""
    profile = db.get(Profile, student_id)
    if profile is None or profile.role != "student":
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such student."})

    settings = get_settings()
    client = create_client(settings.supabase_url, settings.supabase_service_role_key)
    result = client.auth.admin.generate_link({"type": "recovery", "email": profile.email})

    log_admin_action(db, admin.id, "student.reset_password", "profile", str(profile.id))
    db.commit()
    return ResetPasswordResponse(reset_link=result.properties.action_link)


@router.post("/students/bulk-assign-batch", response_model=BulkAssignBatchResponse)
def bulk_assign_batch(
    body: BulkAssignBatchRequest,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> BulkAssignBatchResponse:
    batch = None
    if body.batch_id:
        batch = db.get(Batch, uuid.UUID(body.batch_id))
        if batch is None:
            raise HTTPException(
                status_code=422, detail={"code": "invalid_batch", "message": "No such batch.", "field": "batch_id"}
            )
    student_uuids = [uuid.UUID(x) for x in body.student_ids]
    students = db.query(Profile).filter(Profile.id.in_(student_uuids), Profile.role == "student").all()
    for p in students:
        p.batch_id = batch.id if batch else None

    log_admin_action(
        db, admin.id, "student.bulk_assign_batch", "batch", str(batch.id) if batch else None,
        {"count": len(students), "student_ids": body.student_ids},
    )
    db.commit()
    return BulkAssignBatchResponse(count=len(students))


# --- Subscriptions (Phase 9: manual admin overrides only — comped access,
# offline payments, support goodwill. The real purchase flow is entirely
# app/billing (checkout -> Razorpay webhook -> _activate_plan) and is
# untouched by any of this.) ---


def _subscription_response(profile: Profile, plan_name: str | None) -> SubscriptionActionResponse:
    return SubscriptionActionResponse(
        student_id=str(profile.id), plan_status=profile.plan_status, plan_name=plan_name,
        plan_started_at=profile.plan_started_at, plan_expires_at=profile.plan_expires_at,
    )


@router.post("/students/{student_id}/subscription/grant", response_model=SubscriptionActionResponse)
def grant_subscription(
    student_id: uuid.UUID,
    body: GrantSubscriptionRequest,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> SubscriptionActionResponse:
    """Activates a plan without a real payment — sets the exact same fields
    Razorpay's webhook does (app/billing/service.py's _activate_plan), so
    every existing access check (require_active_plan, dashboard gating)
    treats it identically to a real purchase. Never touches `payments` —
    there is no order to record."""
    profile = db.get(Profile, student_id)
    if profile is None or profile.role != "student":
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such student."})
    try:
        plan = get_active_plan_by_code(db, body.plan_code)
    except PlanNotFoundError as exc:
        raise HTTPException(status_code=404, detail={"code": "plan_not_found", "message": str(exc)}) from exc

    now = datetime.now(timezone.utc)
    profile.plan_status = "active"
    profile.plan_id = plan.id
    profile.plan_started_at = now
    profile.plan_expires_at = now + timedelta(days=plan.validity_days)
    profile.active_payment_id = None

    log_admin_action(
        db, admin.id, "subscription.grant", "profile", str(profile.id),
        {"plan_code": plan.code, "reason": body.reason},
    )
    db.commit()
    db.refresh(profile)
    return _subscription_response(profile, plan.name)


@router.post("/students/{student_id}/subscription/extend", response_model=SubscriptionActionResponse)
def extend_subscription(
    student_id: uuid.UUID,
    body: ExtendSubscriptionRequest,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> SubscriptionActionResponse:
    profile = db.get(Profile, student_id)
    if profile is None or profile.role != "student":
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such student."})
    if profile.plan_id is None:
        raise HTTPException(
            status_code=422, detail={"code": "no_subscription", "message": "This student has no plan to extend."}
        )

    now = datetime.now(timezone.utc)
    # Extending a lapsed plan starts the extension from now, not from the
    # old expiry — same "never let a stacked extension imply free time
    # already elapsed" reasoning as _activate_plan's renewal case.
    base = profile.plan_expires_at if profile.plan_expires_at and profile.plan_expires_at > now else now
    profile.plan_expires_at = base + timedelta(days=body.days)
    profile.plan_status = "active"

    log_admin_action(
        db, admin.id, "subscription.extend", "profile", str(profile.id), {"days": body.days, "reason": body.reason},
    )
    db.commit()
    db.refresh(profile)
    plan = db.get(Plan, profile.plan_id)
    return _subscription_response(profile, plan.name if plan else None)


@router.post("/students/{student_id}/subscription/cancel", response_model=SubscriptionActionResponse)
def cancel_subscription(
    student_id: uuid.UUID,
    body: CancelSubscriptionRequest,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> SubscriptionActionResponse:
    """Revokes access immediately by expiring the plan — never clears
    plan_id, so the student's plan history stays intact (Rules.md:
    soft-disable, never delete)."""
    profile = db.get(Profile, student_id)
    if profile is None or profile.role != "student":
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such student."})
    if profile.plan_status != "active":
        raise HTTPException(
            status_code=422, detail={"code": "not_active", "message": "This student has no active plan to cancel."}
        )

    profile.plan_status = "expired"
    profile.plan_expires_at = datetime.now(timezone.utc)

    log_admin_action(db, admin.id, "subscription.cancel", "profile", str(profile.id), {"reason": body.reason})
    db.commit()
    db.refresh(profile)
    plan = db.get(Plan, profile.plan_id)
    return _subscription_response(profile, plan.name if plan else None)


# --- Batches ---


def _batch_response(b: Batch, student_count: int) -> BatchResponse:
    return BatchResponse(
        id=str(b.id), name=b.name, standard=b.standard, code=b.code, description=b.description,
        is_active=b.is_active, student_count=student_count, created_at=b.created_at, updated_at=b.updated_at,
    )


@router.get("/batches", response_model=Page[BatchResponse])
def list_batches(
    is_active: bool | None = Query(default=None),
    params: PageParams = Depends(),
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Page[BatchResponse]:
    query = db.query(Batch)
    if is_active is not None:
        query = query.filter(Batch.is_active == is_active)
    total = query.count()
    rows = query.order_by(Batch.created_at.desc()).offset(params.offset).limit(params.page_size).all()

    counts = (
        dict(
            db.query(Profile.batch_id, func.count(Profile.id))
            .filter(Profile.batch_id.in_([b.id for b in rows]))
            .group_by(Profile.batch_id)
            .all()
        )
        if rows
        else {}
    )
    return Page(
        items=[_batch_response(b, counts.get(b.id, 0)) for b in rows],
        total=total, page=params.page, page_size=params.page_size,
    )


@router.post("/batches", response_model=BatchResponse, status_code=201)
def create_batch(
    body: BatchCreate,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> BatchResponse:
    batch = Batch(
        id=uuid.uuid4(), name=body.name, standard=body.standard, code=body.code, description=body.description,
    )
    db.add(batch)
    db.flush()
    log_admin_action(db, admin.id, "batch.create", "batch", str(batch.id), {"name": batch.name})
    db.commit()
    db.refresh(batch)
    return _batch_response(batch, 0)


@router.patch("/batches/{batch_id}", response_model=BatchResponse)
def update_batch(
    batch_id: uuid.UUID,
    body: BatchUpdate,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> BatchResponse:
    batch = db.get(Batch, batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such batch."})
    if body.name is not None:
        batch.name = body.name
    if body.standard is not None:
        batch.standard = body.standard
    if body.code is not None:
        batch.code = body.code
    if body.description is not None:
        batch.description = body.description
    if body.is_active is not None:
        batch.is_active = body.is_active
    log_admin_action(db, admin.id, "batch.update", "batch", str(batch.id))
    db.commit()
    db.refresh(batch)
    student_count = db.query(Profile).filter(Profile.batch_id == batch.id).count()
    return _batch_response(batch, student_count)


@router.delete("/batches/{batch_id}", status_code=204)
def deactivate_batch(
    batch_id: uuid.UUID,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> None:
    """Soft-disable only (Rules.md) — students keep batch_id pointing at it
    (a deactivated batch just drops out of active dropdowns); use
    bulk_assign_batch to actually move students off it first if desired."""
    batch = db.get(Batch, batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such batch."})
    batch.is_active = False
    log_admin_action(db, admin.id, "batch.deactivate", "batch", str(batch.id))
    db.commit()
