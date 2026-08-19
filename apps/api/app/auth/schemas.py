from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class CompleteSignupRequest(BaseModel):
    full_name: str = Field(min_length=1, max_length=200)
    date_of_birth: date
    # Required only when date_of_birth computes to under 18 — enforced in
    # the router, not here, since that requires app.auth.service.is_minor().
    parent_email: str | None = Field(default=None, max_length=320)


class ProfileResponse(BaseModel):
    id: str
    email: str
    full_name: str
    role: Literal["student", "admin"]
    date_of_birth: date | None
    is_minor: bool | None
    created_at: datetime
    consent_status: Literal["pending", "verified", "rejected"] | None = None
    consent_parent_email: str | None = None
    target_exam_year: int | None = None
    theme_preference: Literal["standard", "high-contrast"] | None = None
    font_size_preference: Literal["standard", "large"] | None = None


class SubmitParentEmailRequest(BaseModel):
    parent_email: str = Field(min_length=3, max_length=320)


class ConsentInfoResponse(BaseModel):
    student_name: str
    student_email: str


class VerifyConsentRequest(BaseModel):
    token: str = Field(min_length=1)


class VerifyConsentResponse(BaseModel):
    status: Literal["verified"]
    student_name: str


class UpdatePreferencesRequest(BaseModel):
    target_exam_year: int | None = Field(default=None, ge=2024, le=2035)
    theme_preference: Literal["standard", "high-contrast"] | None = None
    font_size_preference: Literal["standard", "large"] | None = None
