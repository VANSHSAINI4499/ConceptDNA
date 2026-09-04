from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.models import Profile
from app.core.db import get_db
from app.core.security import require_active_plan
from app.milestones.schemas import MilestoneProgressResponse, MilestoneStartResponse
from app.milestones.service import (
    compute_milestone_progress,
    get_milestone_config,
    is_milestone_unlocked,
)
from app.tests.service import InsufficientQuestionsError, StudentStandardNotSetError, generate_milestone_test

router = APIRouter(prefix="/milestones", tags=["milestones"])


@router.get("", response_model=MilestoneProgressResponse)
def get_milestone_progress(
    student: Profile = Depends(require_active_plan),
    db: Session = Depends(get_db),
) -> MilestoneProgressResponse:
    return compute_milestone_progress(db, student.id)


@router.post("/{sequence_order}/start", response_model=MilestoneStartResponse, status_code=201)
def start_milestone_test(
    sequence_order: int,
    student: Profile = Depends(require_active_plan),
    db: Session = Depends(get_db),
) -> MilestoneStartResponse:
    """The one real server-side unlock gate (Phase 4, phases_of_question.md):
    a request naming ANY sequence_order — not just the "next" one — is
    checked here against this student's own real progress before a Test
    row is ever created. There is no way to reach this milestone's
    questions except through this check; POST /tests itself rejects
    test_type="milestone" outright (see app/tests/service.py's
    generate_test), so there is no second, uncheck­ed path to the same
    questions.
    """
    config = get_milestone_config(db, sequence_order)
    if config is None:
        raise HTTPException(
            status_code=404, detail={"code": "not_found", "message": "No such milestone."}
        )

    if not is_milestone_unlocked(db, student.id, sequence_order):
        raise HTTPException(
            status_code=403,
            detail={
                "code": "milestone_locked",
                "message": f"Milestone {sequence_order} is locked. Clear the previous milestone first.",
            },
        )

    try:
        test = generate_milestone_test(db, student.id, config)
    except StudentStandardNotSetError as exc:
        raise HTTPException(
            status_code=400, detail={"code": "standard_not_set", "message": str(exc)}
        ) from exc
    except InsufficientQuestionsError as exc:
        raise HTTPException(
            status_code=400, detail={"code": "insufficient_questions", "message": str(exc)}
        ) from exc
    return MilestoneStartResponse(test_id=str(test.id))
