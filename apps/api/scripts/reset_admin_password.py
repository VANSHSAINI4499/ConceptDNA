from app.core.config import get_settings
from supabase import create_client
from app.core.db import SessionLocal
from sqlalchemy import text

def reset_password():
    settings = get_settings()
    sb = create_client(settings.supabase_url, settings.supabase_service_role_key)
    db = SessionLocal()
    try:
        user = db.execute(text("select id from auth.users where email = 'admin.test@conceptdna.internal'")).first()
        if not user:
            print("User not found")
            return
        res = sb.auth.admin.update_user_by_id(str(user[0]), {"password": "Admin@123456"})
        print("Updated password for:", res.user.email)
    finally:
        db.close()

if __name__ == "__main__":
    reset_password()
