from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.models import Profile
from app.core.db import get_db
from app.core.security import require_active_plan
from app.recovery_engine.schemas import RecoveryMissionsResponse
from app.recovery_engine.service import get_recovery_missions
from app.tests.service import StudentStandardNotSetError

router = APIRouter(prefix="/recovery", tags=["recovery"])


@router.get("/missions", response_model=RecoveryMissionsResponse)
def list_recovery_missions(
    student: Profile = Depends(require_active_plan),
    db: Session = Depends(get_db),
) -> RecoveryMissionsResponse:
    try:
        return get_recovery_missions(db, student.id)
    except StudentStandardNotSetError as exc:
        raise HTTPException(
            status_code=400, detail={"code": "standard_not_set", "message": str(exc)}
        ) from exc
