import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from app.admin_users.router import invite_admin_endpoint, update_admin_user
from app.admin_users.schemas import AdminUserUpdate, InviteAdminRequest
from app.admin_users.service import AdminAlreadyExistsError, AdminNotFoundError


def _admin():
    admin = MagicMock()
    admin.id = uuid.uuid4()
    return admin


def test_invite_admin_endpoint_maps_duplicate_to_422():
    db = MagicMock()
    with patch("app.admin_users.router.invite_admin", side_effect=AdminAlreadyExistsError("already exists")):
        with pytest.raises(HTTPException) as exc_info:
            invite_admin_endpoint(InviteAdminRequest(email="a@b.com", full_name="A B"), admin=_admin(), db=db)
    assert exc_info.value.status_code == 422


def test_invite_admin_endpoint_logs_and_returns_the_link():
    db = MagicMock()
    fake_profile = SimpleNamespace(
        id=uuid.uuid4(), full_name="A B", email="a@b.com", is_active=True, created_at=datetime(2026, 9, 5, tzinfo=timezone.utc),
    )
    with patch("app.admin_users.router.invite_admin", return_value=(fake_profile, "https://link")):
        response = invite_admin_endpoint(InviteAdminRequest(email="a@b.com", full_name="A B"), admin=_admin(), db=db)

    assert response.invite_link == "https://link"
    assert response.admin.email == "a@b.com"
    assert db.commit.called


def test_update_admin_user_404_for_unknown_admin():
    db = MagicMock()
    with patch("app.admin_users.router.update_admin_active", side_effect=AdminNotFoundError("No such admin.")):
        with pytest.raises(HTTPException) as exc_info:
            update_admin_user(uuid.uuid4(), AdminUserUpdate(is_active=False), admin=_admin(), db=db)
    assert exc_info.value.status_code == 404


def test_update_admin_user_deactivates():
    db = MagicMock()
    fake_profile = SimpleNamespace(
        id=uuid.uuid4(), full_name="A B", email="a@b.com", is_active=False, created_at=datetime(2026, 9, 5, tzinfo=timezone.utc),
    )
    with patch("app.admin_users.router.update_admin_active", return_value=fake_profile):
        response = update_admin_user(fake_profile.id, AdminUserUpdate(is_active=False), admin=_admin(), db=db)

    assert response.is_active is False
    assert db.commit.called
