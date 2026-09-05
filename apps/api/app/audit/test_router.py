"""Coverage for the real Audit Logs read UI (ADMIN_PANEL_BUILD.md Phase 12)
over the Phase 2 audit_logs table. Same MagicMock/no-real-DB style as
app/ai_analysis/test_router.py.
"""

import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from app.audit.router import get_audit_log, list_audit_logs
from app.core.pagination import PageParams


def _admin():
    admin = MagicMock()
    admin.id = uuid.uuid4()
    return admin


def _log(**overrides):
    defaults = dict(
        id=uuid.uuid4(), actor_id=uuid.uuid4(), action="student.deactivate", entity_type="profile",
        entity_id=str(uuid.uuid4()), details={"reason": "test"}, created_at=datetime(2026, 9, 5, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def test_list_audit_logs_maps_actor_names():
    log = _log()
    db = MagicMock()
    db.query.return_value.order_by.return_value.offset.return_value.limit.return_value.all.return_value = [log]
    db.query.return_value.count.return_value = 1
    db.query.return_value.filter.return_value.all.return_value = [SimpleNamespace(id=log.actor_id, full_name="Test Admin")]

    page = list_audit_logs(
        actor_id=None, action=None, entity_type=None, date_from=None, date_to=None,
        params=PageParams(page=1, page_size=20), admin=_admin(), db=db,
    )

    assert page.total == 1
    assert page.items[0].actor_name == "Test Admin"
    assert page.items[0].action == "student.deactivate"


def test_get_audit_log_404_for_missing_entry():
    db = MagicMock()
    db.get.return_value = None
    with pytest.raises(HTTPException) as exc_info:
        get_audit_log(uuid.uuid4(), admin=_admin(), db=db)
    assert exc_info.value.status_code == 404


def test_get_audit_log_returns_full_detail():
    log = _log()
    db = MagicMock()
    db.get.side_effect = lambda model, id_: log if id_ == log.id else SimpleNamespace(id=log.actor_id, full_name="Test Admin")

    result = get_audit_log(log.id, admin=_admin(), db=db)

    assert result.actor_name == "Test Admin"
    assert result.details == {"reason": "test"}
