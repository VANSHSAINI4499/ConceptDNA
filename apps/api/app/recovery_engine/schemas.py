from pydantic import BaseModel


class RecoveryMission(BaseModel):
    subject: str
    topic: str
    accuracy_mastery: float
    confidence: float
    questions_attempted: int
    questions_correct: int
    # Human-readable, server-composed so the frontend never has to
    # reconstruct "why this topic" copy from raw numbers itself.
    reason: str
    # Computed from real approved-question inventory for this exact topic
    # (see app/recovery_engine/service.py._suggested_session) — the
    # frontend should send these back verbatim to createTest's config,
    # not a hardcoded count/mix, or the request can fail on a narrow
    # topic with sparse question coverage.
    suggested_count: int
    suggested_difficulty_mix: dict[str, float]


class RecoveryMissionsResponse(BaseModel):
    missions: list[RecoveryMission]
    has_data: bool
