from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class CompleteSignupRequest(BaseModel):
    full_name: str = Field(min_length=1, max_length=200)
    date_of_birth: date


class ProfileResponse(BaseModel):
    id: str
    email: str
    full_name: str
    role: Literal["student", "admin"]
    date_of_birth: date | None
    is_minor: bool | None
    created_at: datetime
    consent_status: Literal["pending", "verified", "rejected"] | None = None
