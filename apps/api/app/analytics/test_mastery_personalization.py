"""Coverage for Phase 8's personalization (phases_of_question.md):
recommend_difficulty_mix derives a practice difficulty mix from a
student's real TopicMastery, never a single fixed sequence. Same
MagicMock/SimpleNamespace, no-real-DB style as test_analytics.py.
"""

import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

from app.analytics.mastery import (
    DEFAULT_DIFFICULTY_MIX,
    STRONG_TOPIC_DIFFICULTY_MIX,
    WEAK_TOPIC_DIFFICULTY_MIX,
    recommend_difficulty_mix,
)


def _mastery_row(accuracy_mastery, confidence):
    return SimpleNamespace(accuracy_mastery=accuracy_mastery, confidence=confidence)


def _db_returning(rows):
    db = MagicMock()
    db.query.return_value.filter_by.return_value.filter_by.return_value.all.return_value = rows
    db.query.return_value.filter_by.return_value.all.return_value = rows
    return db


def test_no_mastery_data_falls_back_to_the_default_mix():
    db = _db_returning([])
    result = recommend_difficulty_mix(db, uuid.uuid4(), "Physics", "Laws of Motion")
    assert result == DEFAULT_DIFFICULTY_MIX


def test_low_confidence_mastery_is_not_trusted_yet():
    # High accuracy but only 1 real attempt behind it (confidence below
    # MIN_CONFIDENCE_FOR_PERSONALIZATION) — treated as not-yet-known,
    # same as no data at all, not assumed strong.
    db = _db_returning([_mastery_row(accuracy_mastery=95.0, confidence=0.1)])
    result = recommend_difficulty_mix(db, uuid.uuid4(), "Physics", "Laws of Motion")
    assert result == DEFAULT_DIFFICULTY_MIX


def test_weak_topic_gets_the_reinforcement_mix():
    db = _db_returning([_mastery_row(accuracy_mastery=40.0, confidence=0.9)])
    result = recommend_difficulty_mix(db, uuid.uuid4(), "Physics", "Laws of Motion")
    assert result == WEAK_TOPIC_DIFFICULTY_MIX


def test_strong_topic_stops_getting_the_easy_default_mix():
    db = _db_returning([_mastery_row(accuracy_mastery=90.0, confidence=0.9)])
    result = recommend_difficulty_mix(db, uuid.uuid4(), "Physics", "Laws of Motion")
    assert result == STRONG_TOPIC_DIFFICULTY_MIX
    assert result["easy"] < DEFAULT_DIFFICULTY_MIX["easy"]


def test_moderate_mastery_gets_the_balanced_default():
    db = _db_returning([_mastery_row(accuracy_mastery=68.0, confidence=0.9)])
    result = recommend_difficulty_mix(db, uuid.uuid4(), "Physics", "Laws of Motion")
    assert result == DEFAULT_DIFFICULTY_MIX


def test_two_students_with_different_history_get_different_mixes():
    """Directly pins the phase's own checklist item: two students with
    different performance histories on the same topic must not get the
    same fixed sequence."""
    weak_student_db = _db_returning([_mastery_row(accuracy_mastery=30.0, confidence=0.9)])
    strong_student_db = _db_returning([_mastery_row(accuracy_mastery=92.0, confidence=0.9)])

    weak_mix = recommend_difficulty_mix(weak_student_db, uuid.uuid4(), "Physics", "Laws of Motion")
    strong_mix = recommend_difficulty_mix(strong_student_db, uuid.uuid4(), "Physics", "Laws of Motion")

    assert weak_mix != strong_mix
    assert weak_mix["easy"] > strong_mix["easy"]
    assert weak_mix["hard"] < strong_mix["hard"]


def test_no_topic_averages_across_the_whole_subjects_confident_rows():
    db = _db_returning([
        _mastery_row(accuracy_mastery=90.0, confidence=0.9),
        _mastery_row(accuracy_mastery=80.0, confidence=0.9),
    ])
    result = recommend_difficulty_mix(db, uuid.uuid4(), "Physics", topic=None)
    assert result == STRONG_TOPIC_DIFFICULTY_MIX  # average 85 >= STRONG_ACCURACY_THRESHOLD
