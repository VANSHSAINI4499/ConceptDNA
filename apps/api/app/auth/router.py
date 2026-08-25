from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.consent import hash_token
from app.auth.models import ConsentRecord, PhoneVerificationAttempt, Profile
from app.auth.schemas import (
    ChangePhoneRequest,
    CompleteSignupRequest,
    ConsentInfoResponse,
    ProfileResponse,
    SubmitParentEmailRequest,
    UpdatePreferencesRequest,
    VerifyConsentRequest,
    VerifyConsentResponse,
    VerifyPhoneRequest,
)
from app.auth.service import get_or_create_profile, is_minor
from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import get_current_profile, get_current_user_claims
from app.services.msg91 import Msg91Error, verify_widget_access_token
from app.services.phone import normalize_phone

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
        consent_parent_email=consent.parent_email if consent else None,
        target_exam_year=profile.target_exam_year,
        theme_preference=profile.theme_preference,
        font_size_preference=profile.font_size_preference,
        phone=profile.phone,
        phone_verified=profile.phone_verified,
        phone_verified_at=profile.phone_verified_at,
        plan_status=profile.plan_status,
        plan_expires_at=profile.plan_expires_at,
    )


def _lookup_consent_by_token(db: Session, token: str) -> ConsentRecord:
    """Shared by both public consent-verification endpoints below. Deliberately
    returns the same 404 for "no such token" and "expired" — an attacker
    probing tokens shouldn't be able to distinguish the two."""
    consent = db.query(ConsentRecord).filter_by(token_hash=hash_token(token)).one_or_none()
    if consent is None:
        raise HTTPException(status_code=404, detail={"code": "invalid_token", "message": "This link is invalid."})
    if consent.token_expires_at is not None and consent.token_expires_at < datetime.now(timezone.utc):
        raise HTTPException(
            status_code=404,
            detail={"code": "expired_token", "message": "This link has expired. Ask the school to send a new one."},
        )
    return consent


@router.get("/consent-info", response_model=ConsentInfoResponse)
def get_consent_info(token: str, db: Session = Depends(get_db)) -> ConsentInfoResponse:
    """Public — no login. Lets the /consent/verify page show the parent who
    they're about to confirm consent for before asking them to click
    anything."""
    consent = _lookup_consent_by_token(db, token)
    return ConsentInfoResponse(student_name=consent.student.full_name, student_email=consent.student.email)


@router.post("/verify-consent", response_model=VerifyConsentResponse)
def verify_consent(payload: VerifyConsentRequest, db: Session = Depends(get_db)) -> VerifyConsentResponse:
    """Public — no login (the parent has no account). The explicit POST
    triggered by a button click on /consent/verify, not a bare GET on the
    emailed link itself, is what makes this "verifiable consent" rather
    than "whoever clicked a link" — a link-scanner or email-client
    prefetch can't trigger it."""
    consent = _lookup_consent_by_token(db, payload.token)
    if consent.status != "verified":
        consent.status = "verified"
        consent.verified_at = datetime.now(timezone.utc)
        # One-time use: burn the token so the link can't be replayed.
        consent.token_hash = None
        consent.token_expires_at = None
        db.commit()
    return VerifyConsentResponse(status="verified", student_name=consent.student.full_name)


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

    if is_minor(payload.date_of_birth) and not (payload.parent_email and "@" in payload.parent_email):
        raise HTTPException(
            status_code=400,
            detail={
                "code": "parent_email_required",
                "message": "A parent or guardian email is required for accounts under 18.",
            },
        )

    profile = get_or_create_profile(
        db,
        user_id=claims["sub"],
        email=email,
        full_name=payload.full_name,
        date_of_birth=payload.date_of_birth,
        parent_email=payload.parent_email,
    )
    return _to_response(db, profile)


@router.get("/me", response_model=ProfileResponse)
def read_me(
    profile: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    return _to_response(db, profile)


@router.post("/consent/parent-email", response_model=ProfileResponse)
def submit_parent_email(
    payload: SubmitParentEmailRequest,
    profile: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    """Retroactive path for minor accounts created before parent_email was
    captured at signup — lets the (still-gated) student self-report their
    own parent's contact so Admin has someone to send the verification
    link to. Does not itself change consent status."""
    if not profile.is_minor:
        raise HTTPException(
            status_code=400, detail={"code": "not_minor", "message": "This account doesn't need parental consent."}
        )
    consent = db.query(ConsentRecord).filter_by(student_id=profile.id).one_or_none()
    if consent is None:
        consent = ConsentRecord(student_id=profile.id, status="pending")
        db.add(consent)
    consent.parent_email = payload.parent_email
    db.commit()
    db.refresh(profile)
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


def _log_phone_attempt(db: Session, profile_id, phone: str, success: bool) -> None:
    db.add(PhoneVerificationAttempt(profile_id=profile_id, phone=phone, success=success))
    db.commit()


@router.post("/phone/verify", response_model=ProfileResponse)
def verify_phone(
    payload: VerifyPhoneRequest,
    profile: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    """Server-side source of truth for phone verification — the MSG91
    widget's client-side `success` callback is never trusted on its own.
    Re-verifies the widget's access-token against MSG91 here, and only
    then flips phone_verified. Rate-limited via the append-only
    phone_verification_attempts ledger (MSG91's widget already owns
    OTP-level resend/expiry/attempt limits on its own side)."""
    settings = get_settings()
    window_start = datetime.now(timezone.utc) - timedelta(minutes=settings.phone_verification_window_minutes)
    recent_attempts = (
        db.query(PhoneVerificationAttempt)
        .filter(
            PhoneVerificationAttempt.profile_id == profile.id,
            PhoneVerificationAttempt.created_at >= window_start,
        )
        .count()
    )
    if recent_attempts >= settings.phone_verification_max_attempts:
        raise HTTPException(
            status_code=429,
            detail={
                "code": "too_many_attempts",
                "message": "Too many attempts. Please wait a few minutes and try again.",
            },
        )

    try:
        phone = normalize_phone(payload.phone)
    except ValueError:
        raise HTTPException(
            status_code=400, detail={"code": "invalid_phone", "message": "Enter a valid 10-digit mobile number."}
        )

    try:
        verified_identifier = verify_widget_access_token(payload.access_token)
    except Msg91Error as exc:
        _log_phone_attempt(db, profile.id, phone, success=False)
        raise HTTPException(status_code=400, detail={"code": exc.code, "message": str(exc)})

    try:
        verified_phone = normalize_phone(verified_identifier)
    except ValueError:
        verified_phone = None

    if verified_phone != phone:
        _log_phone_attempt(db, profile.id, phone, success=False)
        raise HTTPException(
            status_code=400,
            detail={"code": "phone_mismatch", "message": "The verified number does not match what you entered."},
        )

    conflict = (
        db.query(Profile)
        .filter(Profile.phone == phone, Profile.phone_verified.is_(True), Profile.id != profile.id)
        .one_or_none()
    )
    if conflict is not None:
        _log_phone_attempt(db, profile.id, phone, success=False)
        raise HTTPException(
            status_code=409,
            detail={
                "code": "phone_already_registered",
                "message": "This phone number is already verified on another account.",
            },
        )

    profile.phone = phone
    profile.phone_verified = True
    profile.phone_verified_at = datetime.now(timezone.utc)
    db.add(PhoneVerificationAttempt(profile_id=profile.id, phone=phone, success=True))
    db.commit()
    db.refresh(profile)
    return _to_response(db, profile)


@router.patch("/phone", response_model=ProfileResponse)
def change_phone(
    payload: ChangePhoneRequest,
    profile: Profile = Depends(get_current_profile),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    """Entering a new number always clears verification server-side first —
    the client can never carry phone_verified=true across a number change.
    The student must go through /auth/phone/verify again for the new
    number."""
    try:
        phone = normalize_phone(payload.phone)
    except ValueError:
        raise HTTPException(
            status_code=400, detail={"code": "invalid_phone", "message": "Enter a valid 10-digit mobile number."}
        )
    profile.phone = phone
    profile.phone_verified = False
    profile.phone_verified_at = None
    db.commit()
    db.refresh(profile)
    return _to_response(db, profile)
