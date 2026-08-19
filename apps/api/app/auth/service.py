from datetime import date

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.models import ConsentRecord, Profile

MINOR_AGE_CUTOFF = 18


def calculate_age(dob: date, as_of: date | None = None) -> int:
    as_of = as_of or date.today()
    years = as_of.year - dob.year
    if (as_of.month, as_of.day) < (dob.month, dob.day):
        years -= 1
    return years


def is_minor(dob: date) -> bool:
    return calculate_age(dob) < MINOR_AGE_CUTOFF


def get_or_create_profile(
    db: Session,
    *,
    user_id: str,
    email: str,
    full_name: str,
    date_of_birth: date,
    parent_email: str | None = None,
) -> Profile:
    """Idempotent: a repeat call (e.g. a returning user completing signup
    again after an out-of-band email confirmation) returns the existing
    profile rather than erroring or duplicating the consent record.
    """
    existing = db.get(Profile, user_id)
    if existing is not None:
        return existing

    minor = is_minor(date_of_birth)
    profile = Profile(
        id=user_id,
        email=email,
        full_name=full_name,
        # Self-serve signup is Student-only — Admin is provisioned via
        # scripts/create_admin.py, never through this path (see PRD.md).
        role="student",
        date_of_birth=date_of_birth,
        is_minor=minor,
    )
    db.add(profile)
    try:
        db.flush()
    except IntegrityError:
        # Lost a race against a concurrent call for the same user_id (e.g. a
        # double form submission) — the other call already created the row.
        db.rollback()
        return db.get(Profile, user_id)  # type: ignore[return-value]

    if minor:
        # No token yet — Admin generates and hands out the verification
        # link from /admin/consent-review (see app/auth/consent.py).
        db.add(ConsentRecord(student_id=profile.id, status="pending", parent_email=parent_email))

    db.commit()
    db.refresh(profile)
    return profile
