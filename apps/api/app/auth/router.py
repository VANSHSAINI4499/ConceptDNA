from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.models import ConsentRecord, Profile
from app.auth.schemas import CompleteSignupRequest, ProfileResponse
from app.auth.service import get_or_create_profile
from app.core.db import get_db
from app.core.security import get_current_profile, get_current_user_claims

router = APIRouter(prefix="/auth", tags=["auth"])


def _to_response(db: Session, profile: Profile) -> ProfileResponse:
    consent = db.query(ConsentRecord).filter_by(student_id=profile.id).one_or_none()
    return ProfileResponse(
        id=str(profile.id),
        email=profile.email,
        full_name=profile.full_name,
        role=profile.role,
        date_of_birth=profile.date_of_birth,
        is_minor=profile.is_minor,
        created_at=profile.created_at,
        consent_status=consent.status if consent else None,
    )


@router.post("/complete-signup", response_model=ProfileResponse)
def complete_signup(
    payload: CompleteSignupRequest,
    claims: dict = Depends(get_current_user_claims),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    email = claims.get("email")
    if not email:
        raise HTTPException(
            status_code=400, detail={"code": "no_email", "message": "Account has no email on record."}
        )

    profile = get_or_create_profile(
        db,
        user_id=claims["sub"],
        email=email,
        full_name=payload.full_name,
        date_of_birth=payload.date_of_birth,
    )
    return _to_response(db, profile)


@router.get("/me", response_model=ProfileResponse)
def read_me(
    profile: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    return _to_response(db, profile)
