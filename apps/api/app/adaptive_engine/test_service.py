"""Coverage for the Adaptive Engine admin config layer (ADMIN_PANEL_BUILD.md
Phase 10). Same MagicMock/no-real-DB style as app/billing/test_service.py.
"""

import uuid
from unittest.mock import MagicMock

from app.adaptive_engine.service import DEFAULT_VALUES, create_config_version, get_active_config_values


def test_get_active_config_values_returns_shipped_defaults_when_no_row_exists():
    db = MagicMock()
    db.query.return_value.filter_by.return_value.one_or_none.return_value = None

    values = get_active_config_values(db)

    assert values == DEFAULT_VALUES
    assert values is not DEFAULT_VALUES  # a copy, never the module's own dict


def test_get_active_config_values_merges_override_over_defaults():
    db = MagicMock()
    active_row = MagicMock(config={"recent_attempts_window": 8})
    db.query.return_value.filter_by.return_value.one_or_none.return_value = active_row

    values = get_active_config_values(db)

    assert values["recent_attempts_window"] == 8  # overridden
    assert values["max_weak_topics_per_set"] == DEFAULT_VALUES["max_weak_topics_per_set"]  # untouched key falls back


def test_create_config_version_deactivates_previous_and_increments_version():
    db = MagicMock()
    db.query.return_value.scalar.return_value = 3  # current max version

    row = create_config_version(db, uuid.uuid4(), {"recent_attempts_window": 10}, "Tuning test")

    db.query.return_value.filter_by.return_value.update.assert_called_once_with({"is_active": False})
    assert row.version == 4
    assert row.is_active is True
    assert row.config == {"recent_attempts_window": 10}
    db.commit.assert_called_once()
