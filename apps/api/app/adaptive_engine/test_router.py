import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from app.adaptive_engine.router import get_current_config, save_config_version, simulate
from app.adaptive_engine.schemas import AdaptiveEngineConfigCreate, AdaptiveEngineValues, SimulateRequest
from app.tests.service import StudentStandardNotSetError


def _admin():
    admin = MagicMock()
    admin.id = uuid.uuid4()
    return admin


def _values(**overrides) -> dict:
    defaults = dict(
        recent_attempts_window=5, min_attempts_for_adaptive_subject=20, min_attempts_for_topic_confidence=3,
        adaptive_pool_weights={"weak": 0.5, "recent_mistakes": 0.2, "exploration": 0.2, "maintenance": 0.1},
        baseline_pool_weights={"exploration": 0.3, "coverage": 0.4, "light_targeting": 0.3},
        weakness_score_weights={
            "accuracy": 0.35, "recent_mistakes": 0.2, "difficulty_failure": 0.2,
            "time_inefficiency": 0.1, "regression": 0.15,
        },
        max_weak_topics_per_set=5, max_recent_mistake_topics=5, max_exploration_topics=4, max_maintenance_topics=4,
    )
    defaults.update(overrides)
    return defaults


def test_get_current_config_returns_synthetic_default_when_no_row_exists():
    db = MagicMock()
    db.query.return_value.filter_by.return_value.order_by.return_value.first.return_value = None

    response = get_current_config(admin=_admin(), db=db)

    assert response.version == 0
    assert response.is_active is True


def test_save_config_version_rejects_bad_weights():
    with pytest.raises(Exception):  # pydantic ValidationError — weights don't sum to 1.0
        AdaptiveEngineValues(**_values(adaptive_pool_weights={"weak": 0.9, "recent_mistakes": 0.2, "exploration": 0.2, "maintenance": 0.1}))


def test_save_config_version_logs_and_commits():
    db = MagicMock()
    admin = _admin()
    fake_row = SimpleNamespace(
        id=uuid.uuid4(), version=1, config=_values(), notes="test", is_active=True,
        created_by=admin.id, created_at=datetime(2026, 9, 5, tzinfo=timezone.utc),
    )

    with patch("app.adaptive_engine.router.create_config_version", return_value=fake_row) as mock_create:
        response = save_config_version(
            AdaptiveEngineConfigCreate(values=AdaptiveEngineValues(**_values()), notes="test"), admin=admin, db=db,
        )

    mock_create.assert_called_once()
    assert response.version == 1
    assert db.commit.called


def test_simulate_422_when_student_standard_not_set():
    db = MagicMock()
    with patch("app.adaptive_engine.router._require_student_standard", side_effect=StudentStandardNotSetError(uuid.uuid4())):
        with pytest.raises(HTTPException) as exc_info:
            simulate(SimulateRequest(student_id=str(uuid.uuid4()), subject="Physics"), admin=_admin(), db=db)
    assert exc_info.value.status_code == 422


def test_simulate_uses_draft_values_over_saved_active_config():
    db = MagicMock()
    draft_values = AdaptiveEngineValues(**_values(recent_attempts_window=99))

    with (
        patch("app.adaptive_engine.router._require_student_standard", return_value="12th"),
        patch("app.adaptive_engine.router._seen_question_ids", return_value=set()),
        patch("app.adaptive_engine.router.get_active_config_values") as mock_get_active,
        patch(
            "app.adaptive_engine.router.select_adaptive_practice_questions",
            return_value=([SimpleNamespace(id=uuid.uuid4())], {"strategy": "baseline", "pools": []}),
        ) as mock_select,
    ):
        response = simulate(
            SimulateRequest(student_id=str(uuid.uuid4()), subject="Physics", values=draft_values),
            admin=_admin(), db=db,
        )

    mock_get_active.assert_not_called()  # draft values given — never falls back to the saved active config
    assert mock_select.call_args.kwargs["engine_config"]["recent_attempts_window"] == 99
    assert response.question_count == 1
