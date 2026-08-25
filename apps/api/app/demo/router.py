import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.demo.models import DemoAttempt
from app.demo.schemas import (
    CreateDemoAttemptRequest,
    DemoAttemptResponse,
    SubmitDemoAttemptRequest,
)

# Public, unauthenticated — mirrors the /demo page itself (no login, no
# database call at question-render time). Only the name-capture + result
# round trip touches the backend; see app/demo/models.py for why this
# doesn't join into the real students/tests schema.
router = APIRouter(prefix="/demo", tags=["demo"])


def _response(attempt: DemoAttempt) -> DemoAttemptResponse:
    return DemoAttemptResponse(
        id=str(attempt.id),
        name=attempt.name,
        status=attempt.status,
        created_at=attempt.created_at,
        submitted_at=attempt.submitted_at,
        total_questions=attempt.total_questions,
        correct_count=attempt.correct_count,
        wrong_count=attempt.wrong_count,
        unattempted_count=attempt.unattempted_count,
        score=float(attempt.score) if attempt.score is not None else None,
        accuracy_percentage=(
            float(attempt.accuracy_percentage) if attempt.accuracy_percentage is not None else None
        ),
        subject_breakdown=attempt.subject_breakdown,
    )


def _get_attempt_or_404(db: Session, attempt_id: uuid.UUID) -> DemoAttempt:
    attempt = db.get(DemoAttempt, attempt_id)
    if attempt is None:
        raise HTTPException(
            status_code=404, detail={"code": "not_found", "message": "No such demo attempt."}
        )
    return attempt


@router.post("/attempts", response_model=DemoAttemptResponse, status_code=201)
def create_demo_attempt(
    body: CreateDemoAttemptRequest, db: Session = Depends(get_db)
) -> DemoAttemptResponse:
    # .strip() + explicit emptiness check rather than Pydantic's min_length,
    # which would accept a whitespace-only string as "non-empty" — the
    # frontend already blocks this, but the server is the actual source of
    # truth per Rules.md, not just a mirror of the client check.
    name = body.name.strip()
    if not name:
        raise HTTPException(
            status_code=400,
            detail={"code": "name_required", "message": "Enter your name to start the demo test.", "field": "name"},
        )
    attempt = DemoAttempt(name=name)
    db.add(attempt)
    db.commit()
    db.refresh(attempt)
    return _response(attempt)


@router.get("/attempts/{attempt_id}", response_model=DemoAttemptResponse)
def get_demo_attempt(attempt_id: uuid.UUID, db: Session = Depends(get_db)) -> DemoAttemptResponse:
    return _response(_get_attempt_or_404(db, attempt_id))


@router.post("/attempts/{attempt_id}/submit", response_model=DemoAttemptResponse)
def submit_demo_attempt(
    attempt_id: uuid.UUID,
    body: SubmitDemoAttemptRequest,
    db: Session = Depends(get_db),
) -> DemoAttemptResponse:
    attempt = _get_attempt_or_404(db, attempt_id)

    if attempt.status == "submitted":
        # Idempotent: a retry (double-click, refresh mid-request) returns
        # the already-persisted result instead of overwriting it.
        return _response(attempt)

    if body.correct_count + body.wrong_count + body.unattempted_count != body.total_questions:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "invalid_breakdown",
                "message": "correct_count + wrong_count + unattempted_count must equal total_questions.",
            },
        )

    attempt.status = "submitted"
    attempt.submitted_at = datetime.now(timezone.utc)
    attempt.total_questions = body.total_questions
    attempt.correct_count = body.correct_count
    attempt.wrong_count = body.wrong_count
    attempt.unattempted_count = body.unattempted_count
    attempt.score = body.score
    attempt.accuracy_percentage = body.accuracy_percentage
    attempt.subject_breakdown = [item.model_dump() for item in body.subject_breakdown]
    db.commit()
    db.refresh(attempt)
    return _response(attempt)
