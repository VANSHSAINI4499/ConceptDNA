import uuid

from sqlalchemy.orm import Session

from app.roles_permissions.models import Permission, Role, RolePermission


class RoleNotFoundError(Exception):
    pass


class PermissionNotFoundError(Exception):
    pass


def get_matrix(db: Session) -> tuple[list[Role], list[Permission], dict[str, list[str]]]:
    roles = db.query(Role).order_by(Role.name).all()
    permissions = db.query(Permission).order_by(Permission.key).all()
    grants: dict[str, list[str]] = {str(r.id): [] for r in roles}
    for rp in db.query(RolePermission).all():
        grants.setdefault(str(rp.role_id), []).append(str(rp.permission_id))
    return roles, permissions, grants


def set_grant(db: Session, admin_id: uuid.UUID, role_id: uuid.UUID, permission_id: uuid.UUID, granted: bool) -> None:
    """Toggles one cell of the matrix. Sidebar-visibility scope only
    (ADMIN_PANEL_BUILD.md Phase 12 build log) — this never touches the
    backend's require_admin dependency, so revoking a module here can
    never lock any admin out of the underlying API."""
    if db.get(Role, role_id) is None:
        raise RoleNotFoundError("No such role.")
    if db.get(Permission, permission_id) is None:
        raise PermissionNotFoundError("No such permission.")

    existing = (
        db.query(RolePermission)
        .filter(RolePermission.role_id == role_id, RolePermission.permission_id == permission_id)
        .one_or_none()
    )
    if granted and existing is None:
        db.add(RolePermission(role_id=role_id, permission_id=permission_id, granted_by=admin_id))
    elif not granted and existing is not None:
        db.delete(existing)
    db.commit()


def get_permission_keys_for_role(db: Session, role_name: str) -> list[str]:
    role = db.query(Role).filter(Role.name == role_name).one_or_none()
    if role is None:
        return []
    return [
        p.key
        for p in db.query(Permission)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .filter(RolePermission.role_id == role.id)
        .all()
    ]
