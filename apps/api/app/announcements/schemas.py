from datetime import datetime

from pydantic import BaseModel, model_validator


class AnnouncementCreate(BaseModel):
    title: str
    body: str
    target_type: str
    target_batch_id: str | None = None
    target_plan_id: str | None = None
    starts_at: datetime
    ends_at: datetime | None = None

    @model_validator(mode="after")
    def _validate(self) -> "AnnouncementCreate":
        if self.target_type not in ("all", "batch", "plan"):
            raise ValueError("target_type must be 'all', 'batch', or 'plan'.")
        if self.target_type == "batch" and not self.target_batch_id:
            raise ValueError("target_batch_id is required when target_type is 'batch'.")
        if self.target_type == "plan" and not self.target_plan_id:
            raise ValueError("target_plan_id is required when target_type is 'plan'.")
        if self.ends_at is not None and self.ends_at <= self.starts_at:
            raise ValueError("ends_at must be after starts_at.")
        return self


class AnnouncementUpdate(BaseModel):
    title: str | None = None
    body: str | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None


class AnnouncementResponse(BaseModel):
    id: str
    title: str
    body: str
    target_type: str
    target_batch_id: str | None
    target_plan_id: str | None
    starts_at: datetime
    ends_at: datetime | None
    status: str
    created_at: datetime
    updated_at: datetime


class StudentAnnouncementItem(BaseModel):
    id: str
    title: str
    body: str
    starts_at: datetime
    ends_at: datetime | None
