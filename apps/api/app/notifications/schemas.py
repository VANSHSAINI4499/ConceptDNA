from datetime import datetime

from pydantic import BaseModel, Field, model_validator


class NotificationTemplateCreate(BaseModel):
    name: str = Field(min_length=1)
    trigger_event: str | None = None
    subject: str = Field(min_length=1)
    body_html: str = Field(min_length=1)


class NotificationTemplateUpdate(BaseModel):
    name: str | None = None
    trigger_event: str | None = None
    subject: str | None = None
    body_html: str | None = None
    is_active: bool | None = None


class NotificationTemplateResponse(BaseModel):
    id: str
    name: str
    trigger_event: str | None
    subject: str
    body_html: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class SendNotificationRequest(BaseModel):
    target_type: str
    target_id: str | None = None
    template_id: str | None = None
    subject: str | None = None
    body_html: str | None = None

    @model_validator(mode="after")
    def _validate(self) -> "SendNotificationRequest":
        if self.target_type not in ("student", "batch", "all"):
            raise ValueError("target_type must be 'student', 'batch', or 'all'.")
        if self.target_type in ("student", "batch") and not self.target_id:
            raise ValueError(f"target_id is required when target_type is '{self.target_type}'.")
        if not self.template_id and not (self.subject and self.body_html):
            raise ValueError("Either template_id, or both subject and body_html, are required.")
        return self


class NotificationDeliveryItem(BaseModel):
    id: str
    student_id: str
    student_name: str
    status: str
    error_message: str | None
    sent_at: datetime
    read_at: datetime | None


class NotificationListItem(BaseModel):
    id: str
    subject: str
    target_type: str
    target_id: str | None
    target_label: str
    sent_by_name: str
    recipient_count: int
    sent_count: int
    failed_count: int
    read_count: int
    created_at: datetime


class NotificationDetail(NotificationListItem):
    body_html: str
    deliveries: list[NotificationDeliveryItem]


class StudentNotificationItem(BaseModel):
    id: str
    subject: str
    body_html: str
    status: str
    sent_at: datetime
    read_at: datetime | None
