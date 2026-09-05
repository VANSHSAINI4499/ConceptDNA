from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.audit.service import log_admin_action
from app.auth.models import Profile
from app.core.db import get_db
from app.core.security import get_current_profile, require_admin
from app.platform_settings.schemas import PlatformSettingsResponse, PlatformSettingsUpdate, PublicSettingsResponse
from app.platform_settings.service import get_or_create_settings, get_secret_statuses, update_settings

router = APIRouter(prefix="/admin/settings", tags=["settings"])
public_router = APIRouter(prefix="/settings", tags=["settings"])


def _response(row, updated_by_name: str | None) -> PlatformSettingsResponse:
    return PlatformSettingsResponse(
        platform_name=row.platform_name, support_email=row.support_email, support_phone=row.support_phone,
        maintenance_mode=row.maintenance_mode, default_test_seconds_per_question=row.default_test_seconds_per_question,
        ai_model_choice=row.ai_model_choice, updated_at=row.updated_at, updated_by_name=updated_by_name,
        secrets=get_secret_statuses(),
    )


@router.get("", response_model=PlatformSettingsResponse)
def get_settings_endpoint(admin: Profile = Depends(require_admin), db: Session = Depends(get_db)) -> PlatformSettingsResponse:
    row = get_or_create_settings(db)
    updated_by = db.get(Profile, row.updated_by) if row.updated_by else None
    return _response(row, updated_by.full_name if updated_by else None)


@router.patch("", response_model=PlatformSettingsResponse)
def update_settings_endpoint(
    body: PlatformSettingsUpdate, admin: Profile = Depends(require_admin), db: Session = Depends(get_db)
) -> PlatformSettingsResponse:
    row = update_settings(db, admin.id, **body.model_dump(exclude_unset=True))
    log_admin_action(db, admin.id, "platform_settings.update", "platform_settings", str(row.id), body.model_dump(exclude_unset=True))
    db.commit()
    return _response(row, admin.full_name)


# --- Any authenticated user: the subset safe to show on the student side
# (e.g. a maintenance-mode banner, support contact info). ---


@public_router.get("/public", response_model=PublicSettingsResponse)
def get_public_settings(profile: Profile = Depends(get_current_profile), db: Session = Depends(get_db)) -> PublicSettingsResponse:
    row = get_or_create_settings(db)
    return PublicSettingsResponse(
        platform_name=row.platform_name, support_email=row.support_email, support_phone=row.support_phone,
        maintenance_mode=row.maintenance_mode,
    )
