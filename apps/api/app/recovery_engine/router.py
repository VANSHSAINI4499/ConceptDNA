from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.models import Profile
from app.core.db import get_db
from app.core.security import require_active_plan
from app.recovery_engine.schemas import RecoveryMissionsResponse
from app.recovery_engine.service import get_recovery_missions

router = APIRouter(prefix="/recovery", tags=["recovery"])


@router.get("/missions", response_model=RecoveryMissionsResponse)
def list_recovery_missions(
    student: Profile = Depends(require_active_plan),
    db: Session = Depends(get_db),
) -> RecoveryMissionsResponse:
    return get_recovery_missions(db, student.id)
