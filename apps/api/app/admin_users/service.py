import uuid

from sqlalchemy import text
from sqlalchemy.orm import Session
from supabase import create_client

from app.auth.models import Profile
from app.core.config import get_settings


class AdminAlreadyExistsError(Exception):
    pass


class AdminNotFoundError(Exception):
    pass


def _supabase_admin_client():
    settings = get_settings()
    return create_client(settings.supabase_url, settings.supabase_service_role_key)


def list_admins(db: Session) -> list[Profile]:
    return db.query(Profile).filter(Profile.role == "admin").order_by(Profile.created_at.desc()).all()


def invite_admin(db: Session, email: str, full_name: str) -> tuple[Profile, str]:
    """Real Supabase invite — creates the auth user AND returns a real
    action link the calling admin relays manually (no email provider is
    wired up yet), same "generate a link, admin relays it" convention as
    app/students/router.py's reset_student_password. Admin is deliberately
    not self-serve (Rules.md) — this is the provisioning path replacing
    scripts/create_admin.py's CLI-only flow."""
    existing = db.execute(text("select id from auth.users where email = :email"), {"email": email}).first()
    if existing and db.get(Profile, existing[0]) is not None:
        raise AdminAlreadyExistsError(f"An account already exists for {email}.")

    client = _supabase_admin_client()
    result = client.auth.admin.generate_link({"type": "invite", "email": email})
    user_id = result.user.id

    profile = db.get(Profile, user_id)
    if profile is None:
        profile = Profile(id=user_id, email=email, full_name=full_name, role="admin")
        db.add(profile)
    else:
        profile.role = "admin"
        profile.full_name = full_name
    db.commit()
    db.refresh(profile)
    return profile, result.properties.action_link


def update_admin_active(db: Session, admin_id: uuid.UUID, is_active: bool) -> Profile:
    profile = db.get(Profile, admin_id)
    if profile is None or profile.role != "admin":
        raise AdminNotFoundError("No such admin.")
    profile.is_active = is_active
    db.commit()
    db.refresh(profile)
    return profile


def reset_admin_password(db: Session, admin_id: uuid.UUID) -> str:
    profile = db.get(Profile, admin_id)
    if profile is None or profile.role != "admin":
        raise AdminNotFoundError("No such admin.")
    client = _supabase_admin_client()
    result = client.auth.admin.generate_link({"type": "recovery", "email": profile.email})
    return result.properties.action_link
