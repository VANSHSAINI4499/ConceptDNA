import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.admin_users.schemas import (
    AdminInviteResponse,
    AdminResetPasswordResponse,
    AdminUserListItem,
    AdminUserUpdate,
    InviteAdminRequest,
)
from app.admin_users.service import (
    AdminAlreadyExistsError,
    AdminNotFoundError,
    invite_admin,
    list_admins,
    reset_admin_password,
    update_admin_active,
)
from app.audit.service import log_admin_action
from app.auth.models import Profile
from app.core.db import get_db
from app.core.security import require_admin

router = APIRouter(prefix="/admin/admin-users", tags=["admin-users"])


def _list_item(p: Profile) -> AdminUserListItem:
    return AdminUserListItem(id=str(p.id), full_name=p.full_name, email=p.email, is_active=p.is_active, created_at=p.created_at)


@router.get("", response_model=list[AdminUserListItem])
def list_admin_users(admin: Profile = Depends(require_admin), db: Session = Depends(get_db)) -> list[AdminUserListItem]:
    return [_list_item(p) for p in list_admins(db)]


@router.post("/invite", response_model=AdminInviteResponse, status_code=201)
def invite_admin_endpoint(
    body: InviteAdminRequest, admin: Profile = Depends(require_admin), db: Session = Depends(get_db)
) -> AdminInviteResponse:
    try:
        profile, invite_link = invite_admin(db, body.email, body.full_name)
    except AdminAlreadyExistsError as exc:
        raise HTTPException(status_code=422, detail={"code": "already_exists", "message": str(exc)}) from exc
    log_admin_action(db, admin.id, "admin_user.invite", "profile", str(profile.id), {"email": body.email})
    db.commit()
    return AdminInviteResponse(admin=_list_item(profile), invite_link=invite_link)


@router.patch("/{admin_id}", response_model=AdminUserListItem)
def update_admin_user(
    admin_id: uuid.UUID, body: AdminUserUpdate, admin: Profile = Depends(require_admin), db: Session = Depends(get_db)
) -> AdminUserListItem:
    """Never a hard delete (Rules.md) — deactivating just blocks login via
    the existing require_role choke point (app/core/security.py), same as
    a deactivated student account."""
    try:
        profile = update_admin_active(db, admin_id, body.is_active)
    except AdminNotFoundError as exc:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": str(exc)}) from exc
    log_admin_action(db, admin.id, "admin_user.activate" if body.is_active else "admin_user.deactivate", "profile", str(admin_id))
    db.commit()
    return _list_item(profile)


@router.post("/{admin_id}/reset-password", response_model=AdminResetPasswordResponse)
def reset_admin_password_endpoint(
    admin_id: uuid.UUID, admin: Profile = Depends(require_admin), db: Session = Depends(get_db)
) -> AdminResetPasswordResponse:
    try:
        link = reset_admin_password(db, admin_id)
    except AdminNotFoundError as exc:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": str(exc)}) from exc
    log_admin_action(db, admin.id, "admin_user.reset_password", "profile", str(admin_id))
    db.commit()
    return AdminResetPasswordResponse(reset_link=link)
