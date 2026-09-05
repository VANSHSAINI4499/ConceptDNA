"""Coverage for Admin Users (ADMIN_PANEL_BUILD.md Phase 12) — the real
provisioning path replacing scripts/create_admin.py's CLI-only flow.
Same MagicMock/SimpleNamespace, no-real-Supabase-call style as
app/students/test_students.py (mocks create_client, never calls it).
"""

import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.admin_users.service import (
    AdminAlreadyExistsError,
    AdminNotFoundError,
    invite_admin,
    reset_admin_password,
    update_admin_active,
)


def _admin_profile(**overrides):
    defaults = dict(id=uuid.uuid4(), email="new-admin@example.com", full_name="New Admin", role="admin", is_active=True)
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def test_invite_admin_creates_a_real_profile():
    db = MagicMock()
    db.execute.return_value.first.return_value = None  # no existing auth user
    new_user_id = uuid.uuid4()
    fake_link_result = SimpleNamespace(
        user=SimpleNamespace(id=str(new_user_id)),
        properties=SimpleNamespace(action_link="https://supabase.example/invite?token=abc"),
    )
    fake_client = MagicMock()
    fake_client.auth.admin.generate_link.return_value = fake_link_result
    db.get.return_value = None  # profile doesn't exist yet — created fresh

    with patch("app.admin_users.service._supabase_admin_client", return_value=fake_client):
        profile, link = invite_admin(db, "new-admin@example.com", "New Admin")

    fake_client.auth.admin.generate_link.assert_called_once_with({"type": "invite", "email": "new-admin@example.com"})
    assert link == "https://supabase.example/invite?token=abc"
    added = db.add.call_args[0][0]
    assert added.email == "new-admin@example.com"
    assert added.role == "admin"
    db.commit.assert_called_once()


def test_invite_admin_rejects_an_already_fully_provisioned_account():
    db = MagicMock()
    existing_user_id = uuid.uuid4()
    db.execute.return_value.first.return_value = (existing_user_id,)
    db.get.return_value = _admin_profile(id=existing_user_id)  # profile already exists

    with pytest.raises(AdminAlreadyExistsError):
        invite_admin(db, "already-here@example.com", "Someone")


def test_update_admin_active_deactivates_without_deleting():
    profile = _admin_profile(is_active=True)
    db = MagicMock()
    db.get.return_value = profile

    result = update_admin_active(db, profile.id, False)

    assert result.is_active is False
    db.delete.assert_not_called()


def test_update_admin_active_raises_for_non_admin_profile():
    db = MagicMock()
    db.get.return_value = _admin_profile(role="student")
    with pytest.raises(AdminNotFoundError):
        update_admin_active(db, uuid.uuid4(), False)


def test_update_admin_active_raises_for_missing_profile():
    db = MagicMock()
    db.get.return_value = None
    with pytest.raises(AdminNotFoundError):
        update_admin_active(db, uuid.uuid4(), False)


def test_reset_admin_password_generates_a_real_recovery_link():
    profile = _admin_profile()
    db = MagicMock()
    db.get.return_value = profile
    fake_result = SimpleNamespace(properties=SimpleNamespace(action_link="https://supabase.example/recover?token=xyz"))
    fake_client = MagicMock()
    fake_client.auth.admin.generate_link.return_value = fake_result

    with patch("app.admin_users.service._supabase_admin_client", return_value=fake_client):
        link = reset_admin_password(db, profile.id)

    fake_client.auth.admin.generate_link.assert_called_once_with({"type": "recovery", "email": profile.email})
    assert link == "https://supabase.example/recover?token=xyz"


def test_reset_admin_password_raises_for_non_admin():
    db = MagicMock()
    db.get.return_value = _admin_profile(role="student")
    with pytest.raises(AdminNotFoundError):
        reset_admin_password(db, uuid.uuid4())
