import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from app.roles_permissions.router import get_my_permissions, get_permission_matrix, set_grant_endpoint
from app.roles_permissions.schemas import SetGrantRequest
from app.roles_permissions.service import RoleNotFoundError


def _admin():
    admin = MagicMock()
    admin.id = uuid.uuid4()
    return admin


def test_get_permission_matrix_shapes_roles_permissions_and_grants():
    role = SimpleNamespace(id=uuid.uuid4(), name="admin", description="Full access")
    permission = SimpleNamespace(id=uuid.uuid4(), key="dashboard", label="Dashboard")
    db = MagicMock()

    with patch(
        "app.roles_permissions.router.get_matrix",
        return_value=([role], [permission], {str(role.id): [str(permission.id)]}),
    ):
        response = get_permission_matrix(admin=_admin(), db=db)

    assert response.roles[0].name == "admin"
    assert response.permissions[0].key == "dashboard"
    assert response.grants[str(role.id)] == [str(permission.id)]


def test_set_grant_endpoint_404_for_unknown_role():
    db = MagicMock()
    with patch("app.roles_permissions.router.set_grant", side_effect=RoleNotFoundError("No such role.")):
        with pytest.raises(HTTPException) as exc_info:
            set_grant_endpoint(
                SetGrantRequest(role_id=str(uuid.uuid4()), permission_id=str(uuid.uuid4()), granted=True),
                admin=_admin(), db=db,
            )
    assert exc_info.value.status_code == 404


def test_set_grant_endpoint_logs_and_commits():
    db = MagicMock()
    admin = _admin()
    with patch("app.roles_permissions.router.set_grant") as mock_set:
        set_grant_endpoint(
            SetGrantRequest(role_id=str(uuid.uuid4()), permission_id=str(uuid.uuid4()), granted=True),
            admin=admin, db=db,
        )
    mock_set.assert_called_once()
    assert db.commit.called


def test_get_my_permissions_returns_real_keys_for_current_role():
    profile = MagicMock(role="admin")
    db = MagicMock()
    with patch("app.roles_permissions.router.get_permission_keys_for_role", return_value=["dashboard", "students"]):
        response = get_my_permissions(profile=profile, db=db)

    assert response.role == "admin"
    assert response.permission_keys == ["dashboard", "students"]
