import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.platform_settings.router import get_public_settings, get_settings_endpoint, update_settings_endpoint
from app.platform_settings.schemas import PlatformSettingsUpdate


def _row(**overrides):
    defaults = dict(
        id=uuid.uuid4(), platform_name="ConceptDNA", support_email="help@conceptdna.internal", support_phone=None,
        maintenance_mode=False, default_test_seconds_per_question=None, ai_model_choice=None, updated_by=None,
        updated_at=datetime(2026, 9, 5, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def _admin():
    admin = MagicMock()
    admin.id = uuid.uuid4()
    admin.full_name = "Test Admin"
    return admin


def test_get_settings_endpoint_never_leaks_secret_values():
    row = _row()
    db = MagicMock()
    with (
        patch("app.platform_settings.router.get_or_create_settings", return_value=row),
        patch("app.platform_settings.router.get_secret_statuses", return_value=[]),
    ):
        response = get_settings_endpoint(admin=_admin(), db=db)

    assert response.platform_name == "ConceptDNA"
    assert not hasattr(response, "gemini_api_key")  # the schema itself has no secret-value field


def test_update_settings_endpoint_logs_and_commits():
    row = _row(maintenance_mode=True)
    db = MagicMock()
    admin = _admin()
    with (
        patch("app.platform_settings.router.update_settings", return_value=row) as mock_update,
        patch("app.platform_settings.router.get_secret_statuses", return_value=[]),
    ):
        response = update_settings_endpoint(PlatformSettingsUpdate(maintenance_mode=True), admin=admin, db=db)

    mock_update.assert_called_once()
    assert response.maintenance_mode is True
    assert db.commit.called


def test_get_public_settings_omits_secrets_field_entirely():
    row = _row(maintenance_mode=True)
    db = MagicMock()
    profile = MagicMock()
    with patch("app.platform_settings.router.get_or_create_settings", return_value=row):
        response = get_public_settings(profile=profile, db=db)

    assert response.maintenance_mode is True
    assert not hasattr(response, "secrets")
