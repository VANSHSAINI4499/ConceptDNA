"""Coverage for generate_test's dispatch to the adaptive engine
(phases_of_question.md addendum, approved 2026-08-28): "AI Recommended"
only fires when a practice request has neither a topic nor a
difficulty_mix; Milestone and Mock must never reach it at all. Same
MagicMock/SimpleNamespace, no-real-DB style as test_diagnostic_allocation.py.
"""

import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.tests.schemas import PracticeConfig
from app.tests.service import generate_milestone_test, generate_test


def _mock_db_no_history():
    """_seen_question_ids iterates whatever db.query(...).join(...)
    .filter(...).all() returns — a bare MagicMock's .all() is itself a
    MagicMock, and MagicMock supports __iter__ (returns empty by default),
    so this yields an empty seen-set without any special setup."""
    return MagicMock()


def test_practice_with_no_topic_and_no_difficulty_mix_uses_the_adaptive_engine(monkeypatch):
    captured = {}
    fake_questions = [SimpleNamespace(id=uuid.uuid4()) for _ in range(5)]
    monkeypatch.setattr(
        "app.analytics.adaptive_practice.select_adaptive_practice_questions",
        lambda db, sid, standard, subject, count, seen_question_ids, chapter=None, **kwargs: (
            fake_questions, {"strategy": "adaptive", "pools": [{"pool": "weak", "topic": "X", "count": 5}]}
        ),
    )
    monkeypatch.setattr("app.adaptive_engine.service.get_active_config_values", lambda db: {})

    def fake_persist(db, student_id, test_type, selected, test_config):
        captured["selected"] = selected
        captured["test_config"] = test_config
        return SimpleNamespace(id=uuid.uuid4(), config=test_config)

    monkeypatch.setattr("app.tests.service._persist_generated_test", fake_persist)

    config = PracticeConfig(subject="Physics", count=5, difficulty_mix=None)
    generate_test(_mock_db_no_history(), uuid.uuid4(), "practice", config)

    assert captured["selected"] == fake_questions
    assert captured["test_config"]["difficulty_mix"] is None
    assert captured["test_config"]["adaptive_selection"]["strategy"] == "adaptive"


def test_practice_with_a_topic_does_not_use_the_adaptive_engine(monkeypatch):
    def fail_if_called(*a, **kw):
        raise AssertionError("adaptive engine must not run when a topic is given")

    monkeypatch.setattr("app.analytics.adaptive_practice.select_adaptive_practice_questions", fail_if_called)

    db = _mock_db_no_history()
    # _candidates chains one .filter() per active constraint: status+subject,
    # then topic (set here), then difficulty (every bucket has one, since a
    # real difficulty_mix always names one) — 3 chained filters total.
    big_pool = [SimpleNamespace(id=uuid.uuid4()) for _ in range(50)]
    db.query.return_value.filter.return_value.filter.return_value.filter.return_value.all.return_value = big_pool

    captured = {}

    def fake_persist(db, student_id, test_type, selected, test_config):
        captured["test_config"] = test_config
        return SimpleNamespace(id=uuid.uuid4(), config=test_config)

    monkeypatch.setattr("app.tests.service._persist_generated_test", fake_persist)

    config = PracticeConfig(subject="Physics", topic="Laws of Motion", count=5, difficulty_mix=None)
    generate_test(db, uuid.uuid4(), "practice", config)

    # Personalized per-topic difficulty mix (Phase 8) still applies —
    # just not the multi-topic adaptive engine.
    assert captured["test_config"]["difficulty_mix"] is not None
    assert "adaptive_selection" not in captured["test_config"]


def test_practice_with_an_explicit_difficulty_mix_does_not_use_the_adaptive_engine(monkeypatch):
    def fail_if_called(*a, **kw):
        raise AssertionError("adaptive engine must not run when a difficulty_mix is given")

    monkeypatch.setattr("app.analytics.adaptive_practice.select_adaptive_practice_questions", fail_if_called)

    db = _mock_db_no_history()
    big_pool = [SimpleNamespace(id=uuid.uuid4()) for _ in range(50)]
    db.query.return_value.filter.return_value.filter.return_value.all.return_value = big_pool

    captured = {}
    monkeypatch.setattr(
        "app.tests.service._persist_generated_test",
        lambda db, sid, tt, selected, test_config: captured.setdefault("test_config", test_config)
        or SimpleNamespace(id=uuid.uuid4(), config=test_config),
    )

    config = PracticeConfig(subject="Physics", count=5, difficulty_mix={"easy": 1.0})
    generate_test(db, uuid.uuid4(), "practice", config)

    assert captured["test_config"]["difficulty_mix"] == {"easy": 1.0}


def test_mock_generation_never_touches_the_adaptive_engine(monkeypatch):
    """Checklist J: Mock stays a standardized exam-style selection."""
    def fail_if_called(*a, **kw):
        raise AssertionError("Mock must never call the adaptive engine")

    monkeypatch.setattr("app.analytics.adaptive_practice.select_adaptive_practice_questions", fail_if_called)

    db = _mock_db_no_history()
    db.query.return_value.filter.return_value.all.return_value = [
        SimpleNamespace(id=uuid.uuid4()) for _ in range(45)
    ]
    monkeypatch.setattr(
        "app.tests.service._persist_generated_test",
        lambda db, sid, tt, selected, test_config: SimpleNamespace(id=uuid.uuid4(), config=test_config),
    )

    generate_test(db, uuid.uuid4(), "mock", config=None)
    # No AssertionError raised above means the adaptive engine was never reached.


def test_milestone_generation_never_touches_the_adaptive_engine(monkeypatch):
    """Checklist I: Milestone stays a standardized, uncurated checkpoint."""
    def fail_if_called(*a, **kw):
        raise AssertionError("Milestone must never call the adaptive engine")

    monkeypatch.setattr("app.analytics.adaptive_practice.select_adaptive_practice_questions", fail_if_called)

    db = _mock_db_no_history()
    db.query.return_value.filter.return_value.all.return_value = [
        SimpleNamespace(id=uuid.uuid4()) for _ in range(45)
    ]
    monkeypatch.setattr(
        "app.tests.service._persist_generated_test",
        lambda db, sid, tt, selected, test_config: SimpleNamespace(id=uuid.uuid4(), config=test_config),
    )

    milestone_config = SimpleNamespace(id=uuid.uuid4(), sequence_order=1, question_count=180)
    generate_milestone_test(db, uuid.uuid4(), milestone_config)
    # No AssertionError raised above means the adaptive engine was never reached.


def test_final_selection_is_shuffled_regardless_of_which_path_produced_it(monkeypatch):
    """Checklist H: random order only happens after intelligent selection
    has already picked the final set — _persist_generated_test (unchanged
    by this work) is the one place that shuffles, for every test type."""
    import app.tests.service as service

    fake_questions = [SimpleNamespace(id=uuid.uuid4()) for _ in range(5)]
    monkeypatch.setattr(
        "app.analytics.adaptive_practice.select_adaptive_practice_questions",
        lambda db, sid, standard, subject, count, seen_question_ids, chapter=None, **kwargs: (fake_questions, {"strategy": "baseline", "pools": []}),
    )
    monkeypatch.setattr("app.adaptive_engine.service.get_active_config_values", lambda db: {})

    shuffle_calls = []
    monkeypatch.setattr(service.random, "shuffle", lambda lst: shuffle_calls.append(list(lst)))

    db = _mock_db_no_history()
    db.add = MagicMock()
    db.flush = MagicMock()
    db.commit = MagicMock()
    db.refresh = MagicMock()

    config = PracticeConfig(subject="Physics", count=5, difficulty_mix=None)
    generate_test(db, uuid.uuid4(), "practice", config)

    assert len(shuffle_calls) == 1
    assert {q.id for q in shuffle_calls[0]} == {q.id for q in fake_questions}
