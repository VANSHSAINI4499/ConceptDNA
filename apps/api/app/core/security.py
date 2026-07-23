import logging
from functools import lru_cache

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth.models import Profile
from app.core.config import get_settings
from app.core.db import get_db

bearer_scheme = HTTPBearer(auto_error=False)
logger = logging.getLogger("conceptdna")


@lru_cache
def _jwks_client() -> jwt.PyJWKClient:
    settings = get_settings()
    return jwt.PyJWKClient(f"{settings.supabase_url}/auth/v1/.well-known/jwks.json", cache_keys=True)


def get_current_user_claims(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    """Verifies a Supabase-issued access token against the project's JWKS
    (asymmetric signing keys — this project's key format confirms it's on
    that system, not the legacy shared HS256 secret). Role is never read
    from the token — it's looked up from `profiles` so a client can't
    self-elevate by editing a claim.
    """
    if credentials is None:
        raise HTTPException(
            status_code=401, detail={"code": "unauthenticated", "message": "Missing bearer token."}
        )

    try:
        signing_key = _jwks_client().get_signing_key_from_jwt(credentials.credentials)
        return jwt.decode(
            credentials.credentials,
            signing_key.key,
            algorithms=["ES256", "RS256"],
            audience="authenticated",
            # Tolerates clock skew between this server and Supabase's auth
            # server — never guaranteed to be perfectly in sync.
            leeway=30,
        )
    except (jwt.PyJWTError, jwt.PyJWKClientError) as exc:
        logger.warning("Token verification failed: %r: %s", type(exc).__name__, exc)
        raise HTTPException(
            status_code=401, detail={"code": "invalid_token", "message": "Invalid or expired token."}
        ) from exc


def get_current_user_id(claims: dict = Depends(get_current_user_claims)) -> str:
    return claims["sub"]


def get_current_profile(
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> Profile:
    profile = db.get(Profile, user_id)
    if profile is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "profile_not_found", "message": "No profile exists for this account yet."},
        )
    return profile


def require_role(*roles: str):
    def _dependency(profile: Profile = Depends(get_current_profile)) -> Profile:
        if profile.role not in roles:
            raise HTTPException(
                status_code=403,
                detail={"code": "forbidden", "message": "You do not have access to this resource."},
            )
        return profile

    return _dependency
