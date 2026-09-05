import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.audit.service import log_admin_action
from app.auth.models import Profile
from app.core.db import get_db
from app.core.security import require_admin, require_role
from app.roles_permissions.schemas import (
    MyPermissionsResponse,
    PermissionMatrixResponse,
    PermissionResponse,
    RoleResponse,
    SetGrantRequest,
)
from app.roles_permissions.service import (
    PermissionNotFoundError,
    RoleNotFoundError,
    get_matrix,
    get_permission_keys_for_role,
    set_grant,
)

router = APIRouter(prefix="/admin/roles-permissions", tags=["roles-permissions"])
me_router = APIRouter(prefix="/roles-permissions", tags=["roles-permissions"])


@router.get("/matrix", response_model=PermissionMatrixResponse)
def get_permission_matrix(admin: Profile = Depends(require_admin), db: Session = Depends(get_db)) -> PermissionMatrixResponse:
    roles, permissions, grants = get_matrix(db)
    return PermissionMatrixResponse(
        roles=[RoleResponse(id=str(r.id), name=r.name, description=r.description) for r in roles],
        permissions=[PermissionResponse(id=str(p.id), key=p.key, label=p.label) for p in permissions],
        grants=grants,
    )


@router.post("/grant", status_code=204)
def set_grant_endpoint(
    body: SetGrantRequest, admin: Profile = Depends(require_admin), db: Session = Depends(get_db)
) -> None:
    try:
        set_grant(db, admin.id, uuid.UUID(body.role_id), uuid.UUID(body.permission_id), body.granted)
    except (RoleNotFoundError, PermissionNotFoundError) as exc:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": str(exc)}) from exc
    log_admin_action(
        db, admin.id, "role_permission.grant" if body.granted else "role_permission.revoke",
        "role_permission", body.permission_id, {"role_id": body.role_id, "granted": body.granted},
    )
    db.commit()


# --- Any authenticated user (student or admin): their own role's granted
# sidebar modules, used to drive canAccess() for real instead of a
# hardcoded role check. ---


@me_router.get("/my-permissions", response_model=MyPermissionsResponse)
def get_my_permissions(
    profile: Profile = Depends(require_role("student", "admin")), db: Session = Depends(get_db)
) -> MyPermissionsResponse:
    return MyPermissionsResponse(role=profile.role, permission_keys=get_permission_keys_for_role(db, profile.role))
