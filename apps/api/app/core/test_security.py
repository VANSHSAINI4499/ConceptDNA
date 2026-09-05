"""Unit coverage for Phase 3's plan-status gate (app/core/security.py).
Same MagicMock/SimpleNamespace, no-real-DB style as
app/tests/test_student_security.py.
"""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from app.core.security import _sync_plan_status, get_current_profile, require_active_plan


def _profile(**overrides):
    defaults = dict(role="student", plan_status="none", plan_expires_at=None)
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def test_sync_plan_status_flips_expired_active_plan():
    db = MagicMock()
    profile = _profile(plan_status="active", plan_expires_at=datetime.now(timezone.utc) - timedelta(days=1))

    result = _sync_plan_status(db, profile)

    assert result.plan_status == "expired"
    db.commit.assert_called_once()


def test_sync_plan_status_leaves_active_plan_untouched_before_expiry():
    db = MagicMock()
    profile = _profile(plan_status="active", plan_expires_at=datetime.now(timezone.utc) + timedelta(days=1))

    result = _sync_plan_status(db, profile)

    assert result.plan_status == "active"
    db.commit.assert_not_called()


def test_sync_plan_status_ignores_non_active_statuses():
    db = MagicMock()
    for status in ("none", "pending", "expired"):
        profile = _profile(plan_status=status, plan_expires_at=datetime.now(timezone.utc) - timedelta(days=1))
        result = _sync_plan_status(db, profile)
        assert result.plan_status == status
    db.commit.assert_not_called()


@pytest.mark.parametrize("status", ["none", "pending", "expired"])
def test_require_active_plan_rejects_non_active_student(status):
    profile = _profile(plan_status=status)

    with pytest.raises(HTTPException) as exc_info:
        require_active_plan(profile=profile)

    assert exc_info.value.status_code == 403
    assert exc_info.value.detail["code"] == "plan_inactive"
    assert exc_info.value.detail["plan_status"] == status


def test_require_active_plan_allows_active_student():
    profile = _profile(plan_status="active")
    assert require_active_plan(profile=profile) is profile


def test_get_current_profile_rejects_deactivated_account():
    """Phase 4 (ADMIN_PANEL_BUILD.md): a deactivated Student or Admin account
    must be rejected the moment it's used, not just hidden in the UI."""
    db = MagicMock()
    deactivated = _profile(is_active=False, plan_expires_at=None)
    db.get.return_value = deactivated

    with pytest.raises(HTTPException) as exc_info:
        get_current_profile(user_id="some-user-id", db=db)

    assert exc_info.value.status_code == 403
    assert exc_info.value.detail["code"] == "account_deactivated"


def test_get_current_profile_allows_active_account():
    db = MagicMock()
    active = _profile(is_active=True, plan_status="none", plan_expires_at=None)
    db.get.return_value = active

    result = get_current_profile(user_id="some-user-id", db=db)

    assert result is active
