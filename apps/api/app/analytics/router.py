from collections import defaultdict

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.air_prediction.schemas import AirPredictionResponse
from app.air_prediction.service import predict_air
from app.analytics.models import TopicMastery
from app.analytics.schemas import (
    LearningDnaResponse,
    StudentAnalyticsResponse,
    SubjectMastery,
    TopicMasteryItem,
)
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


@router.get("/learning-dna", response_model=LearningDnaResponse)
def get_learning_dna(
    student: Profile = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> LearningDnaResponse:
    rows = (
        db.query(TopicMastery)
        .filter_by(student_id=student.id)
        .order_by(TopicMastery.subject.asc(), TopicMastery.questions_attempted.desc())
        .all()
    )

    by_subject: dict[str, list[TopicMasteryItem]] = defaultdict(list)
    for r in rows:
        by_subject[r.subject].append(
            TopicMasteryItem(
                topic=r.topic,
                accuracy_mastery=r.accuracy_mastery,
                speed_mastery=r.speed_mastery,
                confidence=r.confidence,
                questions_attempted=r.questions_attempted,
                questions_correct=r.questions_correct,
            )
        )

    return LearningDnaResponse(
        subjects=[SubjectMastery(subject=subject, topics=topics) for subject, topics in by_subject.items()],
        has_data=len(rows) > 0,
    )


@router.get("/air-prediction", response_model=AirPredictionResponse)
def get_air_prediction(
    student: Profile = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> AirPredictionResponse:
    return predict_air(db, student.id)
