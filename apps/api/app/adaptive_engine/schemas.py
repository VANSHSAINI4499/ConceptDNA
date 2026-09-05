from datetime import datetime

from pydantic import BaseModel, Field, model_validator

ADAPTIVE_POOL_KEYS = ("weak", "recent_mistakes", "exploration", "maintenance")
BASELINE_POOL_KEYS = ("exploration", "coverage", "light_targeting")
WEAKNESS_KEYS = ("accuracy", "recent_mistakes", "difficulty_failure", "time_inefficiency", "regression")


def _check_weights(name: str, value: dict[str, float], expected_keys: tuple[str, ...]) -> dict[str, float]:
    if set(value) != set(expected_keys):
        raise ValueError(f"{name} must have exactly these keys: {', '.join(expected_keys)}.")
    total = sum(value.values())
    if not (0.99 <= total <= 1.01):
        raise ValueError(f"{name} weights must sum to 1.0 (got {total:.4f}).")
    return value


class AdaptiveEngineValues(BaseModel):
    """Mirrors app/analytics/adaptive_practice.py's module-level tunable
    constants exactly — see that module for what each one controls."""

    recent_attempts_window: int = Field(gt=0)
    min_attempts_for_adaptive_subject: int = Field(gt=0)
    min_attempts_for_topic_confidence: int = Field(gt=0)
    adaptive_pool_weights: dict[str, float]
    baseline_pool_weights: dict[str, float]
    weakness_score_weights: dict[str, float]
    max_weak_topics_per_set: int = Field(gt=0)
    max_recent_mistake_topics: int = Field(gt=0)
    max_exploration_topics: int = Field(gt=0)
    max_maintenance_topics: int = Field(gt=0)

    @model_validator(mode="after")
    def _validate_weights(self) -> "AdaptiveEngineValues":
        _check_weights("adaptive_pool_weights", self.adaptive_pool_weights, ADAPTIVE_POOL_KEYS)
        _check_weights("baseline_pool_weights", self.baseline_pool_weights, BASELINE_POOL_KEYS)
        _check_weights("weakness_score_weights", self.weakness_score_weights, WEAKNESS_KEYS)
        return self


class AdaptiveEngineConfigCreate(BaseModel):
    values: AdaptiveEngineValues
    notes: str | None = None


class AdaptiveEngineConfigResponse(BaseModel):
    id: str
    version: int
    values: AdaptiveEngineValues
    notes: str | None
    is_active: bool
    created_by: str
    created_at: datetime


class SimulateRequest(BaseModel):
    student_id: str
    subject: str
    count: int = Field(default=20, gt=0, le=100)
    chapter: str | None = None
    values: AdaptiveEngineValues | None = None


class SimulatePoolSlice(BaseModel):
    pool: str
    topic: str | None
    count: int


class SimulateResponse(BaseModel):
    strategy: str
    pools: list[SimulatePoolSlice]
    question_count: int
