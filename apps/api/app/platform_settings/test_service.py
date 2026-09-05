"""Coverage for Platform Settings (ADMIN_PANEL_BUILD.md Phase 12). Same
MagicMock/no-real-DB style as app/adaptive_engine/test_service.py.
"""

import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.platform_settings.service import get_or_create_settings, get_secret_statuses, update_settings


def test_get_or_create_settings_returns_existing_row_without_creating():
    existing = SimpleNamespace(id=uuid.uuid4())
    db = MagicMock()
    db.query.return_value.first.return_value = existing

    result = get_or_create_settings(db)

    assert result is existing
    db.add.assert_not_called()


def test_get_or_create_settings_creates_a_default_row_when_none_exists():
    db = MagicMock()
    db.query.return_value.first.return_value = None

    get_or_create_settings(db)

    assert db.add.called
    db.commit.assert_called_once()


def test_update_settings_only_changes_given_fields():
    row = SimpleNamespace(id=uuid.uuid4(), platform_name="ConceptDNA", maintenance_mode=False, updated_by=None)
    db = MagicMock()
    db.query.return_value.first.return_value = row

    result = update_settings(db, uuid.uuid4(), platform_name=None, maintenance_mode=True)

    assert result.maintenance_mode is True
    assert result.platform_name == "ConceptDNA"  # untouched — None means "leave as is"
    assert result.updated_by is not None


def test_get_secret_statuses_reports_configured_and_missing_honestly():
    fake_settings = SimpleNamespace(
        gemini_api_key="key", razorpay_key_id="", razorpay_key_secret="", razorpay_webhook_secret="",
        resend_api_key="", msg91_auth_key="auth",
        effective_gemini_api_keys=lambda: ["key"],
    )
    with patch("app.platform_settings.service.get_settings", return_value=fake_settings):
        statuses = get_secret_statuses()

    by_name = {s.name: s.configured for s in statuses}
    assert by_name["Gemini API key(s)"] is True
    assert by_name["Razorpay key ID"] is False
    assert by_name["MSG91 auth key"] is True
