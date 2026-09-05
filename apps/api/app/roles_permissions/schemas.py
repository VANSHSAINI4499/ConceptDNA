from datetime import datetime

from pydantic import BaseModel


class RoleResponse(BaseModel):
    id: str
    name: str
    description: str | None


class PermissionResponse(BaseModel):
    id: str
    key: str
    label: str


class PermissionMatrixResponse(BaseModel):
    roles: list[RoleResponse]
    permissions: list[PermissionResponse]
    # grants[role_id] = set of permission_id currently granted to that role.
    grants: dict[str, list[str]]


class SetGrantRequest(BaseModel):
    role_id: str
    permission_id: str
    granted: bool


class MyPermissionsResponse(BaseModel):
    role: str
    permission_keys: list[str]
