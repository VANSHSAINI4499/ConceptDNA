"""One-off: reset the existing Student test account's password so the exam
submission bug can be reproduced live in-browser. Same pattern as the
existing reset_admin_password.py. Throwaway — not meant to be a permanent
script."""
from app.core.config import get_settings
from supabase import create_client
from app.core.db import SessionLocal
from sqlalchemy import text

EMAIL = "manjusaini8273@gmail.com"
NEW_PASSWORD = "StudentTest@123456"


def reset_password():
    settings = get_settings()
    sb = create_client(settings.supabase_url, settings.supabase_service_role_key)
    db = SessionLocal()
    try:
        user = db.execute(text("select id from auth.users where email = :email"), {"email": EMAIL}).first()
        if not user:
            print("User not found")
            return
        res = sb.auth.admin.update_user_by_id(str(user[0]), {"password": NEW_PASSWORD})
        print("Updated password for:", res.user.email)
    finally:
        db.close()


if __name__ == "__main__":
    reset_password()
