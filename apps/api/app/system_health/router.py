from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.models import Profile
from app.core.db import get_db
from app.core.security import require_admin
from app.system_health.schemas import SystemHealthResponse
from app.system_health.service import run_all_checks

router = APIRouter(prefix="/admin/system-health", tags=["system-health"])


@router.get("", response_model=SystemHealthResponse)
def get_system_health(admin: Profile = Depends(require_admin), db: Session = Depends(get_db)) -> SystemHealthResponse:
    """Every check here is real (ADMIN_PANEL_BUILD.md Phase 12: "no fake
    green ticks") — see app/system_health/service.py for what each one
    actually verifies."""
    return SystemHealthResponse(checks=run_all_checks(db))
