"""Provision an Admin account.

Admin is deliberately not a public/self-serve role (see PRD.md) — this is
the only way to create one. Run from apps/api:

    python -m scripts.create_admin --email a@x.com --password ... --full-name "Jane Doe"
"""

import argparse

from sqlalchemy import text
from supabase import create_client
from supabase_auth.errors import AuthApiError

from app.auth.models import Profile
from app.core.config import get_settings
from app.core.db import SessionLocal


def _find_existing_auth_user_id(db, email: str) -> str | None:
    row = db.execute(text("select id from auth.users where email = :email"), {"email": email}).first()
    return str(row[0]) if row else None


def main() -> None:
    parser = argparse.ArgumentParser(description="Provision an Admin account.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--full-name", required=True)
    args = parser.parse_args()

    settings = get_settings()
    supabase = create_client(settings.supabase_url, settings.supabase_service_role_key)

    db = SessionLocal()
    try:
        if db.get(Profile, _find_existing_auth_user_id(db, args.email) or ""):
            print(f"Admin account already fully provisioned: {args.email}")
            return

        try:
            result = supabase.auth.admin.create_user(
                {"email": args.email, "password": args.password, "email_confirm": True}
            )
            user_id = result.user.id
        except AuthApiError as exc:
            # Recovers from a prior run that created the auth user but
            # crashed before the profile row was written (non-atomic across
            # Supabase Auth + our DB) — reuse the existing auth user instead
            # of failing outright.
            if "already been registered" not in str(exc):
                raise
            user_id = _find_existing_auth_user_id(db, args.email)
            if user_id is None:
                raise

        db.add(Profile(id=user_id, email=args.email, full_name=args.full_name, role="admin"))
        db.commit()
    finally:
        db.close()

    print(f"Admin account created: {args.email} ({user_id})")


if __name__ == "__main__":
    main()
