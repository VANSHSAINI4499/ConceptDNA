import logging

import httpx

from app.core.config import get_settings

logger = logging.getLogger("msg91")

VERIFY_ACCESS_TOKEN_URL = "https://control.msg91.com/api/v5/widget/verifyAccessToken"


class Msg91Error(Exception):
    """Raised for every MSG91 widget-verification failure: invalid/expired
    access-token, a non-success MSG91 response, or a network/timeout error
    talking to MSG91 itself. `code`/message are safe to return to the
    client as-is (see app/auth/router.py)."""

    def __init__(self, message: str, code: str = "msg91_error") -> None:
        self.code = code
        super().__init__(message)


def verify_widget_access_token(access_token: str) -> str:
    """Server-side re-verification of an MSG91 OTP Widget access-token.

    The widget (frontend, using the widget-scoped tokenAuth — not a secret
    in the same class as the account authkey) handles OTP generation,
    delivery, and code entry itself; its `success` callback hands the
    frontend an access-token, which is NOT trusted on its own. This call
    uses the real account authkey (server-only, never sent to the browser)
    to independently confirm that token with MSG91 before anything in our
    database changes. Never logs the access-token or any OTP value — only
    the outcome.

    Returns the verified phone/identifier on success.
    """
    settings = get_settings()
    settings.require("msg91_auth_key")

    try:
        response = httpx.post(
            VERIFY_ACCESS_TOKEN_URL,
            json={"authkey": settings.msg91_auth_key, "access-token": access_token},
            timeout=10.0,
        )
    except httpx.HTTPError as exc:
        logger.warning("MSG91 verifyAccessToken network failure: %r", type(exc).__name__)
        raise Msg91Error("Could not reach the verification service. Please try again.", "network_error") from exc

    body = response.json() if response.content else {}
    # MSG91's widget verifyAccessToken response shape: {"type": "success",
    # "message": "<verified phone/email identifier>"} on success, or
    # {"type": "error", "message": "<reason>"} otherwise. Confirm this
    # against MSG91's current widget docs before relying on it in
    # production — their public docs are the source of truth, not this
    # comment.
    if response.status_code != 200 or body.get("type") != "success":
        logger.info("MSG91 verifyAccessToken rejected: status=%s type=%s", response.status_code, body.get("type"))
        raise Msg91Error("This code is invalid or has expired.", "invalid_otp")

    identifier = body.get("message")
    if not identifier:
        raise Msg91Error("Verification response was incomplete.", "msg91_error")
    return identifier
