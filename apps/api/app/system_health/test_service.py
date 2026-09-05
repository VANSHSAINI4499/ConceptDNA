"""Coverage for System Health (ADMIN_PANEL_BUILD.md Phase 12: "no fake
green ticks" — every check is real). Same MagicMock/no-real-network style
as app/billing/test_service.py.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.system_health.service import (
    check_ai_pipeline,
    check_background_worker,
    check_database,
    check_error_rate,
    check_storage,
)


def test_check_database_operational_when_query_succeeds():
    db = MagicMock()
    result = check_database(db)
    assert result.status == "operational"


def test_check_database_down_when_query_raises():
    db = MagicMock()
    db.execute.side_effect = RuntimeError("connection refused")
    result = check_database(db)
    assert result.status == "down"
    assert "connection refused" in result.detail


def test_check_storage_not_configured_when_no_bucket_set():
    with patch("app.system_health.service.get_settings") as mock_settings:
        mock_settings.return_value = SimpleNamespace(supabase_storage_bucket="")
        result = check_storage()
    assert result.status == "not_configured"


def test_check_background_worker_not_configured_when_no_broker_set():
    with patch("app.system_health.service.get_settings") as mock_settings:
        mock_settings.return_value = SimpleNamespace(celery_broker_url="")
        result = check_background_worker()
    assert result.status == "not_configured"


def test_check_ai_pipeline_not_configured_when_no_calls_recorded():
    db = MagicMock()
    db.query.return_value.order_by.return_value.limit.return_value.all.return_value = []
    result = check_ai_pipeline(db)
    assert result.status == "not_configured"


def test_check_ai_pipeline_operational_when_recent_calls_mostly_succeed():
    db = MagicMock()
    recent = [SimpleNamespace(success=True) for _ in range(9)] + [SimpleNamespace(success=False)]
    db.query.return_value.order_by.return_value.limit.return_value.all.return_value = recent
    result = check_ai_pipeline(db)
    assert result.status == "operational"


def test_check_ai_pipeline_down_when_every_recent_call_failed():
    db = MagicMock()
    recent = [SimpleNamespace(success=False) for _ in range(5)]
    db.query.return_value.order_by.return_value.limit.return_value.all.return_value = recent
    result = check_ai_pipeline(db)
    assert result.status == "down"


def test_check_error_rate_not_configured_when_no_calls_in_window():
    db = MagicMock()
    db.query.return_value.filter.return_value.scalar.return_value = 0
    result = check_error_rate(db)
    assert result.status == "not_configured"
