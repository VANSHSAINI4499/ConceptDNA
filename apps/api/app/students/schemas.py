from datetime import date, datetime

from pydantic import BaseModel, Field


class StudentListItem(BaseModel):
    id: str
    full_name: str
    email: str
    is_active: bool
    standard: str | None
    batch_id: str | None
    batch_name: str | None
    plan_status: str
    plan_name: str | None
    plan_expires_at: datetime | None
    consent_status: str | None
    created_at: datetime


class StudentAttemptSummary(BaseModel):
    id: str
    test_type: str
    status: str
    score: float | None
    submitted_at: datetime | None


class StudentDetailResponse(StudentListItem):
    date_of_birth: date | None
    is_minor: bool | None
    phone: str | None
    phone_verified: bool
    total_attempts: int
    submitted_attempts: int
    average_score: float | None
    last_attempt_at: datetime | None
    recent_attempts: list[StudentAttemptSummary]


class StudentUpdate(BaseModel):
    is_active: bool | None = None
    # "" (empty string) clears the assignment — plain None means "leave
    # unchanged" (the standard partial-PATCH convention this codebase uses
    # elsewhere, e.g. QuestionUpdate) — so unassigning needs its own signal.
    batch_id: str | None = None
    clear_batch: bool = False


class ResetPasswordResponse(BaseModel):
    # Same "generate a link, admin relays it manually" convention as
    # ConsentResendResponse — no email provider is wired up yet.
    reset_link: str


class BulkAssignBatchRequest(BaseModel):
    student_ids: list[str]
    batch_id: str | None = None


class BulkAssignBatchResponse(BaseModel):
    count: int


# --- Subscriptions (Phase 9: manual admin overrides only — never a
# replacement for the real checkout/webhook flow in app/billing) ---


class GrantSubscriptionRequest(BaseModel):
    plan_code: str
    reason: str = Field(min_length=1)


class ExtendSubscriptionRequest(BaseModel):
    days: int = Field(gt=0)
    reason: str = Field(min_length=1)


class CancelSubscriptionRequest(BaseModel):
    reason: str = Field(min_length=1)


class SubscriptionActionResponse(BaseModel):
    student_id: str
    plan_status: str
    plan_name: str | None
    plan_started_at: datetime | None
    plan_expires_at: datetime | None


# --- Batches ---


class BatchCreate(BaseModel):
    name: str
    standard: str | None = None
    code: str | None = None
    description: str | None = None


class BatchUpdate(BaseModel):
    name: str | None = None
    standard: str | None = None
    code: str | None = None
    description: str | None = None
    is_active: bool | None = None


class BatchResponse(BaseModel):
    id: str
    name: str
    standard: str | None
    code: str | None
    description: str | None
    is_active: bool
    student_count: int
    created_at: datetime
    updated_at: datetime
