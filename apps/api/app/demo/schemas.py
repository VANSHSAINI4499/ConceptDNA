from datetime import datetime

from pydantic import BaseModel, Field


class CreateDemoAttemptRequest(BaseModel):
    name: str = Field(max_length=200)


class SubjectBreakdownItem(BaseModel):
    subject: str
    correct: int
    total: int


class SubmitDemoAttemptRequest(BaseModel):
    total_questions: int = Field(ge=0)
    correct_count: int = Field(ge=0)
    wrong_count: int = Field(ge=0)
    unattempted_count: int = Field(ge=0)
    score: float
    accuracy_percentage: float = Field(ge=0, le=100)
    subject_breakdown: list[SubjectBreakdownItem]


class DemoAttemptResponse(BaseModel):
    id: str
    name: str
    status: str
    created_at: datetime
    submitted_at: datetime | None
    total_questions: int | None
    correct_count: int | None
    wrong_count: int | None
    unattempted_count: int | None
    score: float | None
    accuracy_percentage: float | None
    subject_breakdown: list[SubjectBreakdownItem] | None
