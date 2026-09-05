"""Coverage for the Recovery Engine's standard-partitioning gate (Phase 9,
QUESTION-BANK-PIPELINE-PLAN.md). Same MagicMock/SimpleNamespace, no-real-DB
style as app/tests/test_student_security.py.
"""

import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from app.recovery_engine.router import list_recovery_missions
from app.recovery_engine.service import _approved_inventory_by_topic, get_recovery_missions
from app.tests.service import StudentStandardNotSetError


def _profile(standard):
    return SimpleNamespace(id=uuid.uuid4(), standard=standard)


def test_approved_inventory_query_includes_a_standard_filter():
    db = MagicMock()
    db.query.return_value.filter.return_value.group_by.return_value.all.return_value = []

    _approved_inventory_by_topic(db, "11th", [("Physics", "Kinematics")])

    filter_call = db.query.return_value.filter.call_args
    standard_clauses = [
        c for c in filter_call.args if getattr(getattr(c, "left", None), "name", None) == "standard"
    ]
    assert len(standard_clauses) == 1
    assert getattr(standard_clauses[0].right, "value", None) == "11th"


def test_approved_inventory_by_topic_returns_empty_without_a_db_round_trip():
    db = MagicMock()

    result = _approved_inventory_by_topic(db, "11th", [])

    assert result == {}
    db.query.assert_not_called()


def test_get_recovery_missions_raises_when_student_standard_is_none():
    db = MagicMock()
    db.get.return_value = _profile(standard=None)

    with pytest.raises(StudentStandardNotSetError):
        get_recovery_missions(db, uuid.uuid4())


def test_get_recovery_missions_raises_when_profile_does_not_exist():
    db = MagicMock()
    db.get.return_value = None

    with pytest.raises(StudentStandardNotSetError):
        get_recovery_missions(db, uuid.uuid4())


def test_router_returns_400_when_student_standard_not_set(monkeypatch):
    monkeypatch.setattr(
        "app.recovery_engine.router.get_recovery_missions",
        lambda db, sid: (_ for _ in ()).throw(StudentStandardNotSetError(sid)),
    )
    with pytest.raises(HTTPException) as exc_info:
        list_recovery_missions(student=MagicMock(id=uuid.uuid4()), db=MagicMock())
    assert exc_info.value.status_code == 400
    assert exc_info.value.detail["code"] == "standard_not_set"
