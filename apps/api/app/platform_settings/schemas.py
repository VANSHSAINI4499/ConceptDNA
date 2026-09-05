from datetime import datetime

from pydantic import BaseModel


class SecretStatusItem(BaseModel):
    name: str
    configured: bool


class PlatformSettingsUpdate(BaseModel):
    platform_name: str | None = None
    support_email: str | None = None
    support_phone: str | None = None
    maintenance_mode: bool | None = None
    default_test_seconds_per_question: float | None = None
    ai_model_choice: str | None = None


class PlatformSettingsResponse(BaseModel):
    platform_name: str
    support_email: str
    support_phone: str | None
    maintenance_mode: bool
    default_test_seconds_per_question: float | None
    ai_model_choice: str | None
    updated_at: datetime
    updated_by_name: str | None
    secrets: list[SecretStatusItem]


class PublicSettingsResponse(BaseModel):
    """What an unauthenticated/student-facing page is allowed to see —
    never the secrets list."""

    platform_name: str
    support_email: str
    support_phone: str | None
    maintenance_mode: bool
