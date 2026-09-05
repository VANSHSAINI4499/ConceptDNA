import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.audit.service import log_admin_action
from app.auth.models import Profile
from app.core.db import get_db
from app.core.security import require_admin
from app.recommendations.models import RecommendationPin
from app.recommendations.schemas import (
    PinRecommendationRequest,
    RecommendationPinResponse,
    StudentRecommendationsResponse,
)
from app.recovery_engine.service import get_recovery_missions
from app.tests.service import StudentStandardNotSetError

router = APIRouter(prefix="/admin/recommendations", tags=["recommendations"])


def _pin_response(pin: RecommendationPin, pinned_by_name: str) -> RecommendationPinResponse:
    return RecommendationPinResponse(
        id=str(pin.id), student_id=str(pin.student_id), subject=pin.subject, topic=pin.topic, note=pin.note,
        is_active=pin.is_active, pinned_by=str(pin.pinned_by), pinned_by_name=pinned_by_name,
        created_at=pin.created_at,
    )


@router.get("/students/{student_id}", response_model=StudentRecommendationsResponse)
def get_student_recommendations(
    student_id: uuid.UUID,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> StudentRecommendationsResponse:
    """The real, live Recovery Engine output for this student (never
    recomputed or altered here) plus any admin pins tracked on top of it."""
    student = db.get(Profile, student_id)
    if student is None or student.role != "student":
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such student."})

    try:
        missions_response = get_recovery_missions(db, student_id)
    except StudentStandardNotSetError:
        missions_response = None

    pins = (
        db.query(RecommendationPin)
        .filter(RecommendationPin.student_id == student_id, RecommendationPin.is_active.is_(True))
        .order_by(RecommendationPin.created_at.desc())
        .all()
    )
    return StudentRecommendationsResponse(
        has_data=missions_response.has_data if missions_response else False,
        missions=missions_response.missions if missions_response else [],
        pins=[_pin_response(p, admin.full_name) for p in pins],
    )


@router.post("/students/{student_id}/pins", response_model=RecommendationPinResponse, status_code=201)
def create_pin(
    student_id: uuid.UUID,
    body: PinRecommendationRequest,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> RecommendationPinResponse:
    student = db.get(Profile, student_id)
    if student is None or student.role != "student":
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such student."})

    pin = RecommendationPin(
        student_id=student_id, subject=body.subject, topic=body.topic, note=body.note, pinned_by=admin.id,
    )
    db.add(pin)
    db.flush()
    log_admin_action(
        db, admin.id, "recommendation.pin", "recommendation_pin", str(pin.id),
        {"student_id": str(student_id), "subject": body.subject, "topic": body.topic},
    )
    db.commit()
    db.refresh(pin)
    return _pin_response(pin, admin.full_name)


@router.delete("/pins/{pin_id}", status_code=204)
def unpin(
    pin_id: uuid.UUID,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> None:
    """Soft-disable only — never deleted (Rules.md)."""
    pin = db.get(RecommendationPin, pin_id)
    if pin is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such pin."})
    pin.is_active = False
    log_admin_action(db, admin.id, "recommendation.unpin", "recommendation_pin", str(pin.id))
    db.commit()
