from datetime import datetime

from pydantic import BaseModel, Field


class InviteAdminRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    full_name: str = Field(min_length=1)


class AdminUserListItem(BaseModel):
    id: str
    full_name: str
    email: str
    is_active: bool
    created_at: datetime


class AdminInviteResponse(BaseModel):
    admin: AdminUserListItem
    invite_link: str


class AdminResetPasswordResponse(BaseModel):
    reset_link: str


class AdminUserUpdate(BaseModel):
    is_active: bool
