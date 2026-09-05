from datetime import datetime

from pydantic import BaseModel

from app.recovery_engine.schemas import RecoveryMission


class PinRecommendationRequest(BaseModel):
    subject: str
    topic: str
    note: str | None = None


class RecommendationPinResponse(BaseModel):
    id: str
    student_id: str
    subject: str
    topic: str
    note: str | None
    is_active: bool
    pinned_by: str
    pinned_by_name: str
    created_at: datetime


class StudentRecommendationsResponse(BaseModel):
    """Wraps the real Recovery Engine output (app/recovery_engine/service.py's
    get_recovery_missions) with any admin pins for the same student — the
    engine's own output is never altered, only annotated."""

    has_data: bool
    missions: list[RecoveryMission]
    pins: list[RecommendationPinResponse]
