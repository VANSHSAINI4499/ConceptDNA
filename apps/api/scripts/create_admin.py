"""Provision an Admin account.

Admin is deliberately not a public/self-serve role (see PRD.md) — this is
the only way to create one. Run from apps/api:

    python -m scripts.create_admin --email a@x.com --password ... --full-name "Jane Doe"
"""

import argparse

from supabase import create_client

from app.auth.models import Profile
from app.core.config import get_settings
from app.core.db import SessionLocal


def main() -> None:
    parser = argparse.ArgumentParser(description="Provision an Admin account.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--full-name", required=True)
    args = parser.parse_args()

    settings = get_settings()
    supabase = create_client(settings.supabase_url, settings.supabase_service_role_key)

    result = supabase.auth.admin.create_user(
        {
            "email": args.email,
            "password": args.password,
            "email_confirm": True,
        }
    )
    user_id = result.user.id

    db = SessionLocal()
    try:
        db.add(
            Profile(
                id=user_id,
                email=args.email,
                full_name=args.full_name,
                role="admin",
            )
        )
        db.commit()
    finally:
        db.close()

    print(f"Admin account created: {args.email} ({user_id})")


if __name__ == "__main__":
    main()
