import uuid

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.platform_settings.models import PlatformSettings
from app.platform_settings.schemas import SecretStatusItem

# Named env-sourced secrets an admin should see the configured/not-configured
# status of, never the value (app/core/config.py is the single source of
# truth — this never duplicates a value into the DB).
_SECRET_SETTINGS = (
    ("Gemini API key(s)", "gemini_api_key"),
    ("Razorpay key ID", "razorpay_key_id"),
    ("Razorpay key secret", "razorpay_key_secret"),
    ("Razorpay webhook secret", "razorpay_webhook_secret"),
    ("Resend API key", "resend_api_key"),
    ("MSG91 auth key", "msg91_auth_key"),
)


def get_or_create_settings(db: Session) -> PlatformSettings:
    row = db.query(PlatformSettings).first()
    if row is None:
        row = PlatformSettings()
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def update_settings(db: Session, admin_id: uuid.UUID, **fields) -> PlatformSettings:
    row = get_or_create_settings(db)
    for key, value in fields.items():
        if value is not None:
            setattr(row, key, value)
    row.updated_by = admin_id
    db.commit()
    db.refresh(row)
    return row


def get_secret_statuses() -> list[SecretStatusItem]:
    settings = get_settings()
    configured_keys = bool(settings.effective_gemini_api_keys())
    items = []
    for name, attr in _SECRET_SETTINGS:
        if attr == "gemini_api_key":
            items.append(SecretStatusItem(name=name, configured=configured_keys))
        else:
            items.append(SecretStatusItem(name=name, configured=bool(getattr(settings, attr, ""))))
    return items
