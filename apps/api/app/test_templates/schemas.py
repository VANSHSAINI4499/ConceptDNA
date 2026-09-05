from datetime import datetime

from pydantic import BaseModel

DEFAULT_MARKING_SCHEME = {"correct": 4, "wrong": -1, "unattempted": 0}


class TestTemplateConfig(BaseModel):
    question_count: int
    difficulty_mix: dict[str, float] | None = None
    marking_scheme: dict[str, int] = DEFAULT_MARKING_SCHEME
    duration_minutes: int


class TestTemplateCreate(BaseModel):
    name: str
    test_type: str
    standard: str
    config: TestTemplateConfig


class TestTemplateUpdate(BaseModel):
    name: str | None = None
    config: TestTemplateConfig | None = None
    available_from: datetime | None = None
    available_until: datetime | None = None


class TestTemplateResponse(BaseModel):
    id: str
    name: str
    test_type: str
    standard: str
    config: dict
    status: str
    available_from: datetime | None
    available_until: datetime | None
    question_count: int
    created_by: str
    created_at: datetime
    updated_at: datetime


class SetTemplateQuestionsRequest(BaseModel):
    question_ids: list[str]


class AssignTemplateRequest(BaseModel):
    # Exactly one of these.
    batch_id: str | None = None
    student_ids: list[str] | None = None


class AssignTemplateResponse(BaseModel):
    assigned_count: int
    already_assigned_count: int
    skipped_wrong_standard_count: int


class TemplateAssignmentItem(BaseModel):
    id: str
    batch_id: str | None
    batch_name: str | None
    student_id: str | None
    student_name: str | None
    student_count: int
    assigned_at: datetime


class ExtendWindowRequest(BaseModel):
    available_until: datetime


# --- Live Tests ---


class LiveAttemptItem(BaseModel):
    attempt_id: str
    student_id: str
    student_name: str
    template_id: str
    template_name: str
    started_at: datetime
    # None when the template predates a duration being set — untimed.
    remaining_seconds: int | None


# --- Test Analytics ---


class TemplateAnalyticsItem(BaseModel):
    template_id: str
    template_name: str
    attempt_count: int
    submitted_count: int
    average_score: float | None
    top_scores: list[dict]
    chapter_accuracy: dict[str, float]
