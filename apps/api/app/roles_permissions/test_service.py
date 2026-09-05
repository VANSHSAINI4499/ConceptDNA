"""Coverage for the real Roles & Permissions matrix (ADMIN_PANEL_BUILD.md
Phase 12). Same MagicMock/no-real-DB style as app/adaptive_engine/
test_service.py.
"""

import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.roles_permissions.service import (
    PermissionNotFoundError,
    RoleNotFoundError,
    get_permission_keys_for_role,
    set_grant,
)


def test_set_grant_adds_a_new_grant():
    role = SimpleNamespace(id=uuid.uuid4())
    permission = SimpleNamespace(id=uuid.uuid4())
    db = MagicMock()
    db.get.side_effect = lambda model, id_: role if id_ == role.id else permission
    db.query.return_value.filter.return_value.one_or_none.return_value = None  # no existing grant

    set_grant(db, uuid.uuid4(), role.id, permission.id, granted=True)

    added = db.add.call_args[0][0]
    assert added.role_id == role.id
    assert added.permission_id == permission.id
    db.commit.assert_called_once()


def test_set_grant_is_idempotent_when_already_granted():
    role = SimpleNamespace(id=uuid.uuid4())
    permission = SimpleNamespace(id=uuid.uuid4())
    db = MagicMock()
    db.get.side_effect = lambda model, id_: role if id_ == role.id else permission
    existing = SimpleNamespace(id=uuid.uuid4())
    db.query.return_value.filter.return_value.one_or_none.return_value = existing

    set_grant(db, uuid.uuid4(), role.id, permission.id, granted=True)

    db.add.assert_not_called()  # already granted — no duplicate row


def test_set_grant_revokes_an_existing_grant():
    role = SimpleNamespace(id=uuid.uuid4())
    permission = SimpleNamespace(id=uuid.uuid4())
    existing = SimpleNamespace(id=uuid.uuid4())
    db = MagicMock()
    db.get.side_effect = lambda model, id_: role if id_ == role.id else permission
    db.query.return_value.filter.return_value.one_or_none.return_value = existing

    set_grant(db, uuid.uuid4(), role.id, permission.id, granted=False)

    db.delete.assert_called_once_with(existing)


def test_set_grant_revoke_is_idempotent_when_not_granted():
    role = SimpleNamespace(id=uuid.uuid4())
    permission = SimpleNamespace(id=uuid.uuid4())
    db = MagicMock()
    db.get.side_effect = lambda model, id_: role if id_ == role.id else permission
    db.query.return_value.filter.return_value.one_or_none.return_value = None

    set_grant(db, uuid.uuid4(), role.id, permission.id, granted=False)

    db.delete.assert_not_called()


def test_set_grant_raises_for_unknown_role():
    db = MagicMock()
    db.get.return_value = None
    with pytest.raises(RoleNotFoundError):
        set_grant(db, uuid.uuid4(), uuid.uuid4(), uuid.uuid4(), granted=True)


def test_set_grant_raises_for_unknown_permission():
    role = SimpleNamespace(id=uuid.uuid4())
    db = MagicMock()
    db.get.side_effect = lambda model, id_: role if id_ == role.id else None
    with pytest.raises(PermissionNotFoundError):
        set_grant(db, uuid.uuid4(), role.id, uuid.uuid4(), granted=True)


def test_get_permission_keys_for_role_returns_empty_for_unknown_role_name():
    db = MagicMock()
    db.query.return_value.filter.return_value.one_or_none.return_value = None
    assert get_permission_keys_for_role(db, "nonexistent") == []


def test_get_permission_keys_for_role_returns_granted_keys():
    role = SimpleNamespace(id=uuid.uuid4())
    db = MagicMock()
    db.query.return_value.filter.return_value.one_or_none.return_value = role
    db.query.return_value.join.return_value.filter.return_value.all.return_value = [
        SimpleNamespace(key="dashboard"), SimpleNamespace(key="students"),
    ]

    assert get_permission_keys_for_role(db, "admin") == ["dashboard", "students"]
