import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from app.ai_analysis.router import generate_analysis_endpoint, get_analysis, list_analyses
from app.ai_analysis.schemas import GenerateAnalysisRequest
from app.ai_analysis.service import StudentNotFoundError
from app.core.pagination import PageParams


def _admin():
    admin = MagicMock()
    admin.id = uuid.uuid4()
    return admin


def _row(**overrides):
    defaults = dict(
        id=uuid.uuid4(), student_id=uuid.uuid4(), test_id=None, status="completed", summary="s",
        strengths=["a"], weaknesses=["b"], recommended_actions=["c"], model_used="gemini-2.5-flash",
        prompt_snapshot="prompt", raw_response_snapshot="{}", input_tokens=100, output_tokens=50,
        estimated_cost_usd=0.001, response_time_ms=800, error_message=None, generated_by=uuid.uuid4(),
        created_at=datetime(2026, 9, 5, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def test_generate_analysis_endpoint_logs_and_commits():
    db = MagicMock()
    row = _row()
    admin = _admin()
    db.get.return_value = SimpleNamespace(full_name="Ananya R.")

    with patch("app.ai_analysis.router.generate_analysis", return_value=row) as mock_generate:
        response = generate_analysis_endpoint(
            GenerateAnalysisRequest(student_id=str(row.student_id)), admin=admin, db=db,
        )

    mock_generate.assert_called_once_with(db, admin.id, uuid.UUID(str(row.student_id)), None)
    assert response.status == "completed"
    assert db.commit.called


def test_generate_analysis_endpoint_404_for_unknown_student():
    db = MagicMock()
    with patch("app.ai_analysis.router.generate_analysis", side_effect=StudentNotFoundError("No such student.")):
        with pytest.raises(HTTPException) as exc_info:
            generate_analysis_endpoint(
                GenerateAnalysisRequest(student_id=str(uuid.uuid4())), admin=_admin(), db=db,
            )
    assert exc_info.value.status_code == 404


def test_get_analysis_404_for_missing_row():
    db = MagicMock()
    db.get.return_value = None
    with pytest.raises(HTTPException) as exc_info:
        get_analysis(uuid.uuid4(), admin=_admin(), db=db)
    assert exc_info.value.status_code == 404


def test_list_analyses_maps_student_names():
    db = MagicMock()
    row = _row()
    db.query.return_value.order_by.return_value.offset.return_value.limit.return_value.all.return_value = [row]
    db.query.return_value.count.return_value = 1
    db.query.return_value.filter.return_value.all.return_value = [SimpleNamespace(id=row.student_id, full_name="Ananya R.")]

    page = list_analyses(student_id=None, status=None, params=PageParams(page=1, page_size=20), admin=_admin(), db=db)

    assert page.total == 1
    assert page.items[0].student_name == "Ananya R."
    assert page.items[0].estimated_cost_usd == 0.001
