from datetime import datetime

from pydantic import BaseModel, Field


class CreateTicketRequest(BaseModel):
    subject: str = Field(min_length=1)
    body: str = Field(min_length=1)
    priority: str = "medium"


class ReplyRequest(BaseModel):
    body: str = Field(min_length=1)


class UpdateTicketRequest(BaseModel):
    status: str | None = None
    priority: str | None = None
    assigned_to: str | None = None


class TicketMessageItem(BaseModel):
    id: str
    sender_id: str
    sender_name: str
    sender_role: str
    body: str
    created_at: datetime


class TicketListItem(BaseModel):
    id: str
    student_id: str
    student_name: str
    subject: str
    status: str
    priority: str
    assigned_to: str | None
    assigned_to_name: str | None
    sla_due_at: datetime
    resolved_at: datetime | None
    created_at: datetime
    updated_at: datetime


class TicketDetail(TicketListItem):
    messages: list[TicketMessageItem]
