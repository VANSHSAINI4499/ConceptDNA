from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.models import ConsentRecord, Profile
from app.auth.schemas import CompleteSignupRequest, ProfileResponse, UpdatePreferencesRequest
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
        target_exam_year=profile.target_exam_year,
        theme_preference=profile.theme_preference,
        font_size_preference=profile.font_size_preference,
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


@router.patch("/preferences", response_model=ProfileResponse)
def update_preferences(
    payload: UpdatePreferencesRequest,
    profile: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    """Purely cosmetic preferences (exam-target year, paper theme, font
    size) — never affects scoring or question selection, so no audit trail
    or admin approval is needed to change them, unlike everything else this
    server treats as authoritative.
    """
    if payload.target_exam_year is not None:
        profile.target_exam_year = payload.target_exam_year
    if payload.theme_preference is not None:
        profile.theme_preference = payload.theme_preference
    if payload.font_size_preference is not None:
        profile.font_size_preference = payload.font_size_preference
    db.commit()
    db.refresh(profile)
    return _to_response(db, profile)
