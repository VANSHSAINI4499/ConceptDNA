import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.ai_analysis.models import StudentAiAnalysis
from app.ai_analysis.schemas import (
    GenerateAnalysisRequest,
    StudentAiAnalysisDetail,
    StudentAiAnalysisListItem,
)
from app.ai_analysis.service import StudentNotFoundError, generate_analysis
from app.audit.service import log_admin_action
from app.auth.models import Profile
from app.core.db import get_db
from app.core.pagination import Page, PageParams
from app.core.security import require_admin

router = APIRouter(prefix="/admin/ai-analysis", tags=["ai-analysis"])


def _list_item(row: StudentAiAnalysis, student_name: str) -> StudentAiAnalysisListItem:
    return StudentAiAnalysisListItem(
        id=str(row.id), student_id=str(row.student_id), student_name=student_name,
        test_id=str(row.test_id) if row.test_id else None, status=row.status, summary=row.summary,
        model_used=row.model_used, estimated_cost_usd=row.estimated_cost_usd, created_at=row.created_at,
    )


def _detail(row: StudentAiAnalysis, student_name: str) -> StudentAiAnalysisDetail:
    return StudentAiAnalysisDetail(
        **_list_item(row, student_name).model_dump(),
        strengths=row.strengths, weaknesses=row.weaknesses, recommended_actions=row.recommended_actions,
        prompt_snapshot=row.prompt_snapshot, raw_response_snapshot=row.raw_response_snapshot,
        input_tokens=row.input_tokens, output_tokens=row.output_tokens, response_time_ms=row.response_time_ms,
        error_message=row.error_message, generated_by=str(row.generated_by),
    )


@router.get("", response_model=Page[StudentAiAnalysisListItem])
def list_analyses(
    student_id: uuid.UUID | None = Query(default=None),
    status: str | None = Query(default=None),
    params: PageParams = Depends(),
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Page[StudentAiAnalysisListItem]:
    query = db.query(StudentAiAnalysis)
    if student_id is not None:
        query = query.filter(StudentAiAnalysis.student_id == student_id)
    if status is not None:
        query = query.filter(StudentAiAnalysis.status == status)
    total = query.count()
    rows = query.order_by(StudentAiAnalysis.created_at.desc()).offset(params.offset).limit(params.page_size).all()

    student_name_by_id = (
        {p.id: p.full_name for p in db.query(Profile).filter(Profile.id.in_([r.student_id for r in rows])).all()}
        if rows
        else {}
    )
    return Page(
        items=[_list_item(r, student_name_by_id.get(r.student_id, "Unknown")) for r in rows],
        total=total, page=params.page, page_size=params.page_size,
    )


@router.get("/{analysis_id}", response_model=StudentAiAnalysisDetail)
def get_analysis(
    analysis_id: uuid.UUID,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> StudentAiAnalysisDetail:
    row = db.get(StudentAiAnalysis, analysis_id)
    if row is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "No such analysis."})
    student = db.get(Profile, row.student_id)
    return _detail(row, student.full_name if student else "Unknown")


@router.post("/generate", response_model=StudentAiAnalysisDetail, status_code=201)
def generate_analysis_endpoint(
    body: GenerateAnalysisRequest,
    admin: Profile = Depends(require_admin),
    db: Session = Depends(get_db),
) -> StudentAiAnalysisDetail:
    """Every call here is a real, billed Gemini request (see
    StudentAiAnalysis's docstring) — never triggered automatically."""
    try:
        row = generate_analysis(
            db, admin.id, uuid.UUID(body.student_id), uuid.UUID(body.test_id) if body.test_id else None,
        )
    except StudentNotFoundError as exc:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": str(exc)}) from exc

    log_admin_action(
        db, admin.id, "ai_analysis.generate", "student_ai_analysis", str(row.id),
        {"student_id": body.student_id, "test_id": body.test_id, "status": row.status},
    )
    db.commit()

    student = db.get(Profile, row.student_id)
    return _detail(row, student.full_name if student else "Unknown")
