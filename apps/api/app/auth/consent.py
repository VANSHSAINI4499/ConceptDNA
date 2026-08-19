import hashlib
import logging
import secrets
from datetime import datetime, timedelta, timezone

from app.core.config import get_settings

logger = logging.getLogger("consent")

# How long a parent has to click the link before it goes stale and Admin
# has to generate a fresh one. Arbitrary but generous — this is a manual
# relay process (no email provider wired up yet), so the parent may not
# see it immediately.
TOKEN_TTL = timedelta(days=7)


def generate_token() -> tuple[str, str, datetime]:
    """Returns (raw_token, token_hash, expires_at). Only the hash is ever
    persisted — the raw token exists only in memory long enough to build
    the link handed back to Admin once, and in the link itself."""
    raw_token = secrets.token_urlsafe(32)
    token_hash = hash_token(raw_token)
    expires_at = datetime.now(timezone.utc) + TOKEN_TTL
    return raw_token, token_hash, expires_at


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def build_verification_link(raw_token: str) -> str:
    base_url = get_settings().frontend_base_url.rstrip("/")
    return f"{base_url}/consent/verify?token={raw_token}"


def log_verification_link(student_email: str, parent_email: str | None, link: str) -> None:
    """No email provider is wired up yet (see Memory.md) — this is the
    interim "send": the link is returned directly to Admin from
    /admin/consent/{id}/resend for manual relay, and logged here as a
    durable audit trail of every link ever issued."""
    logger.info(
        "[CONSENT] Verification link issued for student=%s parent_email=%s: %s",
        student_email,
        parent_email or "(not provided)",
        link,
    )
