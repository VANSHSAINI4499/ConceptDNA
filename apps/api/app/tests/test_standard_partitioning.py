"""Coverage for Phase 9 (QUESTION-BANK-PIPELINE-PLAN.md): Question.standard
== student.standard is now a hard filter on every candidate-selection query,
and generating a test/recovery-mission for a student with no standard set
fails loudly (StudentStandardNotSetError) rather than silently returning an
empty pool — the real bug this phase exists to prevent (see the Phase 9
conversation: the pre-backfill live bank had 1,811 questions and 5 students
all with standard=NULL; NULL never equals NULL in SQL, so a naive filter
would have zeroed every candidate pool the moment it deployed).
"""

import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from app.tests.router import create_test
from app.tests.schemas import TestCreateRequest
from app.tests.service import StudentStandardNotSetError, _candidates, generate_milestone_test, generate_test


def _profile(standard):
    return SimpleNamespace(id=uuid.uuid4(), standard=standard)


def _extract_filter_columns_and_values(mock_query):
    """Every criterion ever passed to .filter(...) on this mock, as
    (column_name, value) pairs — mirrors test_diagnostic_allocation.py's
    _mock_db_with_pools technique for inspecting real SQLAlchemy
    BinaryExpression objects without a real database."""
    pairs = []
    for call in mock_query.filter.call_args_list:
        for criterion in call.args:
            col_name = getattr(getattr(criterion, "left", None), "name", None)
            value = getattr(getattr(criterion, "right", None), "value", None)
            if col_name is not None:
                pairs.append((col_name, value))
    return pairs


def test_candidates_query_includes_a_standard_filter():
    db = MagicMock()
    db.query.return_value.filter.return_value.all.return_value = []

    _candidates(db, standard="11th", subject="Physics", chapter=None, topic=None, difficulty=None)

    pairs = _extract_filter_columns_and_values(db.query.return_value)
    assert ("standard", "11th") in pairs
    assert ("subject", "Physics") in pairs


def test_candidates_with_a_different_standard_produces_a_different_filter_value():
    """The whole point: two students with different standards must never
    resolve to the same query — this is what makes the partition real
    rather than cosmetic."""
    db = MagicMock()
    db.query.return_value.filter.return_value.all.return_value = []

    _candidates(db, standard="dropper", subject="Physics", chapter=None, topic=None, difficulty=None)

    pairs = _extract_filter_columns_and_values(db.query.return_value)
    assert ("standard", "dropper") in pairs
    assert ("standard", "11th") not in pairs


def test_generate_test_raises_when_student_standard_is_none():
    db = MagicMock()
    db.get.return_value = _profile(standard=None)

    with pytest.raises(StudentStandardNotSetError):
        generate_test(db, uuid.uuid4(), "mock", config=None)


def test_generate_test_raises_when_profile_does_not_exist():
    db = MagicMock()
    db.get.return_value = None

    with pytest.raises(StudentStandardNotSetError):
        generate_test(db, uuid.uuid4(), "mock", config=None)


def test_generate_test_proceeds_when_student_standard_is_set(monkeypatch):
    db = MagicMock()
    db.get.return_value = _profile(standard="11th")
    db.query.return_value.filter.return_value.all.return_value = [
        SimpleNamespace(id=uuid.uuid4()) for _ in range(45)
    ]
    monkeypatch.setattr(
        "app.tests.service._persist_generated_test",
        lambda db, sid, tt, selected, test_config: SimpleNamespace(id=uuid.uuid4(), config=test_config),
    )
    # No exception means the standard gate passed and generation proceeded.
    generate_test(db, uuid.uuid4(), "mock", config=None)


def test_generate_milestone_test_raises_when_student_standard_is_none():
    db = MagicMock()
    db.get.return_value = _profile(standard=None)

    with pytest.raises(StudentStandardNotSetError):
        generate_milestone_test(db, uuid.uuid4(), SimpleNamespace(id=uuid.uuid4(), sequence_order=1, question_count=180))


def test_create_test_router_returns_400_when_student_standard_not_set():
    """A raw StudentStandardNotSetError escaping this router would be an
    unhandled 500 (Rules.md: no bare 500s) — must be caught and turned
    into a clear 400, not the generic catch-all's "invalid_request" code."""
    db = MagicMock()
    db.get.return_value = _profile(standard=None)

    body = TestCreateRequest(test_type="mock")
    with pytest.raises(HTTPException) as exc_info:
        create_test(body, student=MagicMock(id=uuid.uuid4()), db=db)
    assert exc_info.value.status_code == 400
    assert exc_info.value.detail["code"] == "standard_not_set"
