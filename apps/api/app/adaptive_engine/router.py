import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.adaptive_engine.models import AdaptiveEngineConfig
from app.adaptive_engine.schemas import (
    AdaptiveEngineConfigCreate,
    AdaptiveEngineConfigResponse,
    SimulateRequest,
    SimulateResponse,
)
from app.adaptive_engine.service import DEFAULT_VALUES, create_config_version, get_active_config_values, list_config_versions
from app.analytics.adaptive_practice import select_adaptive_practice_questions
from app.audit.service import log_admin_action
from app.auth.models import Profile
from app.core.db import get_db
from app.core.security import require_admin
from app.tests.service import StudentStandardNotSetError, _require_student_standard, _seen_question_ids

router = APIRouter(prefix="/admin/adaptive-engine", tags=["adaptive-engine"])


def _config_response(row: AdaptiveEngineConfig) -> AdaptiveEngineConfigResponse:
    return AdaptiveEngineConfigResponse(
        id=str(row.id), version=row.version, values=row.config, notes=row.notes,
        is_active=row.is_active, created_by=str(row.created_by), created_at=row.created_at,
    )


@router.get("/config", response_model=AdaptiveEngineConfigResponse)
def get_current_config(
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdaptiveEngineConfigResponse:
    """The config actually in effect right now — a synthetic "version 0,
    shipped defaults" row when no admin override has ever been saved."""
    row = db.query(AdaptiveEngineConfig).filter_by(is_active=True).order_by(AdaptiveEngineConfig.version.desc()).first()
    if row is None:
        return AdaptiveEngineConfigResponse(
            id="default", version=0, values=DEFAULT_VALUES, notes="Shipped defaults — no override saved yet.",
            is_active=True, created_by="", created_at=datetime.now(timezone.utc),
        )
    return _config_response(row)


@router.get("/versions", response_model=list[AdaptiveEngineConfigResponse])
def get_config_versions(
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[AdaptiveEngineConfigResponse]:
    return [_config_response(r) for r in list_config_versions(db)]


@router.post("/config", response_model=AdaptiveEngineConfigResponse, status_code=201)
def save_config_version(
    body: AdaptiveEngineConfigCreate,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdaptiveEngineConfigResponse:
    """Never edits in place — always a new version, marked active, the
    previous one deactivated (see AdaptiveEngineConfig's docstring)."""
    row = create_config_version(db, admin.id, body.values.model_dump(), body.notes)
    log_admin_action(db, admin.id, "adaptive_engine.config_update", "adaptive_engine_config", str(row.id), {"version": row.version})
    db.commit()
    return _config_response(row)


@router.post("/simulate", response_model=SimulateResponse)
def simulate(
    body: SimulateRequest,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> SimulateResponse:
    """Dry-run only — draws real questions against a real student's real
    history to preview which pools/strategy WOULD run, but creates no
    Test/Attempt row. Uses `body.values` if given (so an admin can preview
    an unsaved draft before committing it), otherwise the currently active
    config."""
    student_id = uuid.UUID(body.student_id)
    try:
        standard = _require_student_standard(db, student_id)
    except StudentStandardNotSetError as exc:
        raise HTTPException(
            status_code=422, detail={"code": "standard_not_set", "message": "This student has no standard set."}
        ) from exc

    engine_config = body.values.model_dump() if body.values else get_active_config_values(db)
    seen_question_ids = _seen_question_ids(db, student_id)

    selected, debug = select_adaptive_practice_questions(
        db, student_id, standard, body.subject, body.count, seen_question_ids, chapter=body.chapter,
        engine_config=engine_config,
    )
    return SimulateResponse(strategy=debug["strategy"], pools=debug["pools"], question_count=len(selected))
