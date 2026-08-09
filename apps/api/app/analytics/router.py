from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.analytics.schemas import StudentAnalyticsResponse
from app.analytics.service import compute_student_analytics
from app.auth.models import Profile
from app.core.db import get_db
from app.core.security import require_role

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/summary", response_model=StudentAnalyticsResponse)
def get_student_analytics(
    student: Profile = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> StudentAnalyticsResponse:
    return compute_student_analytics(db, student.id)
