import logging

import httpx

from app.core.config import get_settings

logger = logging.getLogger("email")

RESEND_API_URL = "https://api.resend.com/emails"


class EmailError(Exception):
    """Raised for every send failure: missing config, network error, or a
    non-2xx response from Resend. Caller (app/billing/service.py) treats
    this as retryable — never as a reason to fail the operation that
    triggered the email."""


def send_email(*, to: str, subject: str, html: str) -> None:
    settings = get_settings()
    try:
        settings.require("resend_api_key", "email_from_address")
    except RuntimeError as exc:
        # Same "retryable, not a hard failure" contract as a network/4xx
        # error below — a missing key today (Vansh hasn't added it yet) is
        # indistinguishable in effect from a transient send failure to the
        # caller (app/billing/service.py), which will simply retry later.
        raise EmailError(str(exc)) from exc

    try:
        response = httpx.post(
            RESEND_API_URL,
            headers={"Authorization": f"Bearer {settings.resend_api_key}"},
            json={"from": settings.email_from_address, "to": [to], "subject": subject, "html": html},
            timeout=10.0,
        )
    except httpx.HTTPError as exc:
        logger.warning("Resend send failed (network): %r", type(exc).__name__)
        raise EmailError("Could not reach the email service.") from exc

    if response.status_code >= 400:
        # Never log `to`/`html` — no need to put a student's email content
        # in server logs for a debuggable failure; the status/body is enough.
        logger.warning("Resend send failed: status=%s body=%s", response.status_code, response.text[:300])
        raise EmailError(f"Email service returned {response.status_code}.")
