"""Coverage for adaptive Practice selection ("AI Recommended" —
phases_of_question.md addendum, approved 2026-08-28). Same
MagicMock/SimpleNamespace, no-real-DB style as test_analytics.py and
app/tests/test_question_exposure.py.

Test cases A-J from the approved plan are called out by letter in each
test's docstring/name where they apply.
"""

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.analytics.adaptive_practice import (
    ADAPTIVE_POOL_WEIGHTS,
    BASELINE_POOL_WEIGHTS,
    MIN_ATTEMPTS_FOR_ADAPTIVE_SUBJECT,
    MIN_ATTEMPTS_FOR_TOPIC_CONFIDENCE,
    RECENT_ATTEMPTS_WINDOW,
    TopicPerformanceProfile,
    _allocate_adaptive_pools,
    _allocate_baseline_pools,
    _draw_with_fallback_expansion,
    _has_sufficient_subject_evidence,
    _reinforcement_difficulty_mix,
    allocate_practice_pools,
    compute_topic_performance_profile,
    score_weakness_priority,
    select_adaptive_practice_questions,
)
from app.questions.models import Question
from app.tests.service import InsufficientQuestionsError


def _question(question_id=None, difficulty="medium"):
    return SimpleNamespace(id=question_id or uuid.uuid4(), difficulty=difficulty)


# ---------------------------------------------------------------------
# compute_topic_performance_profile — recent-vs-overall accuracy, trend,
# difficulty breakdown, exposure
# ---------------------------------------------------------------------

def _profile_db(attempt_rows, question_ids):
    """attempt_rows: list of (is_correct, time_spent_seconds, answered_at,
    difficulty) tuples, already ordered newest-first (matching what the
    real ORDER BY answered_at DESC would produce)."""
    db = MagicMock()

    def query_side_effect(*args):
        m = MagicMock()
        if len(args) == 1 and args[0] is Question.id:
            m.filter.return_value.all.return_value = [(qid,) for qid in question_ids]
        else:
            m.join.return_value.join.return_value.filter.return_value.order_by.return_value.all.return_value = (
                attempt_rows
            )
        return m

    db.query.side_effect = query_side_effect
    return db


def test_profile_with_no_attempts_returns_zeroed_profile_and_no_confidence():
    db = _profile_db([], [])
    profile = compute_topic_performance_profile(db, uuid.uuid4(), "Physics", "Laws of Motion", "Mechanics", set())
    assert profile.total_attempted == 0
    assert profile.recent_accuracy is None
    assert profile.has_sufficient_confidence is False


def test_recent_accuracy_uses_only_the_last_K_attempts_not_all_history():
    """K = RECENT_ATTEMPTS_WINDOW (named constant, not a literal 5 here)."""
    now = datetime(2026, 8, 28, tzinfo=timezone.utc)
    # Newest-first: last K are all correct, everything older is all wrong.
    recent = [(True, 30, now - timedelta(days=i), "medium") for i in range(RECENT_ATTEMPTS_WINDOW)]
    older = [(False, 30, now - timedelta(days=RECENT_ATTEMPTS_WINDOW + i), "medium") for i in range(10)]
    db = _profile_db(recent + older, [])

    profile = compute_topic_performance_profile(db, uuid.uuid4(), "Physics", "X", None, set())

    assert profile.recent_accuracy == 100.0
    assert profile.older_accuracy == 0.0
    assert profile.overall_accuracy < 100.0  # dragged down by the older wrong answers


def test_trend_detects_improvement():
    now = datetime(2026, 8, 28, tzinfo=timezone.utc)
    recent = [(True, 30, now, "medium")] * RECENT_ATTEMPTS_WINDOW
    older = [(False, 30, now - timedelta(days=30), "medium")] * 5
    db = _profile_db(recent + older, [])

    profile = compute_topic_performance_profile(db, uuid.uuid4(), "Physics", "X", None, set())

    assert profile.trend > 0  # improving


def test_trend_detects_regression():
    now = datetime(2026, 8, 28, tzinfo=timezone.utc)
    recent = [(False, 30, now, "medium")] * RECENT_ATTEMPTS_WINDOW
    older = [(True, 30, now - timedelta(days=30), "medium")] * 5
    db = _profile_db(recent + older, [])

    profile = compute_topic_performance_profile(db, uuid.uuid4(), "Physics", "X", None, set())

    assert profile.trend < 0  # regressing


def test_difficulty_accuracy_breakdown_matches_the_easy_medium_hard_example():
    """Mirrors the spec's own worked example: Easy 90% / Medium 55% / Hard 25%."""
    now = datetime(2026, 8, 28, tzinfo=timezone.utc)
    rows = (
        [(True, 20, now, "easy")] * 9 + [(False, 20, now, "easy")] * 1
        + [(True, 30, now, "medium")] * 55 + [(False, 30, now, "medium")] * 45
        + [(True, 40, now, "hard")] * 25 + [(False, 40, now, "hard")] * 75
    )
    db = _profile_db(rows, [])

    profile = compute_topic_performance_profile(db, uuid.uuid4(), "Physics", "Mechanics", None, set())

    assert profile.difficulty_accuracy["easy"] == 90.0
    assert profile.difficulty_accuracy["medium"] == 55.0
    assert profile.difficulty_accuracy["hard"] == 25.0


def test_has_sufficient_confidence_floor():
    now = datetime(2026, 8, 28, tzinfo=timezone.utc)
    db = _profile_db([(True, 10, now, "easy")] * (MIN_ATTEMPTS_FOR_TOPIC_CONFIDENCE - 1), [])
    profile = compute_topic_performance_profile(db, uuid.uuid4(), "Physics", "X", None, set())
    assert profile.has_sufficient_confidence is False

    db2 = _profile_db([(True, 10, now, "easy")] * MIN_ATTEMPTS_FOR_TOPIC_CONFIDENCE, [])
    profile2 = compute_topic_performance_profile(db2, uuid.uuid4(), "Physics", "X", None, set())
    assert profile2.has_sufficient_confidence is True


def test_exposure_count_intersects_seen_ids_with_this_topics_own_questions():
    q1, q2, q3 = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    db = _profile_db([], [q1, q2, q3])
    profile = compute_topic_performance_profile(
        db, uuid.uuid4(), "Physics", "X", None, seen_question_ids={q1, q2, uuid.uuid4()}
    )
    assert profile.exposure_count == 2  # only q1/q2 are both this topic's AND seen


# ---------------------------------------------------------------------
# score_weakness_priority
# ---------------------------------------------------------------------

def _profile(**overrides) -> TopicPerformanceProfile:
    defaults = dict(
        subject="Physics", topic="X", chapter=None, total_attempted=10, total_correct=5,
        overall_accuracy=50.0, recent_accuracy=50.0, older_accuracy=50.0, trend=0.0,
        difficulty_accuracy={}, avg_time_seconds=None, recent_avg_time_seconds=None,
        recent_mistake_count=0, last_attempted_at=None, exposure_count=0, has_sufficient_confidence=True,
    )
    defaults.update(overrides)
    return TopicPerformanceProfile(**defaults)


def test_score_weakness_priority_zero_for_a_topic_with_no_attempts():
    assert score_weakness_priority(_profile(total_attempted=0)) == 0.0


def test_score_weakness_priority_higher_for_lower_recent_accuracy():
    weak = score_weakness_priority(_profile(recent_accuracy=20.0))
    strong = score_weakness_priority(_profile(recent_accuracy=90.0))
    assert weak > strong


def test_score_weakness_priority_increases_with_recent_mistakes():
    few_mistakes = score_weakness_priority(_profile(recent_mistake_count=0))
    many_mistakes = score_weakness_priority(_profile(recent_mistake_count=RECENT_ATTEMPTS_WINDOW))
    assert many_mistakes > few_mistakes


def test_score_weakness_priority_increases_with_difficulty_tier_failure():
    """A student doing fine on medium/hard scores lower than one failing
    them, even at the same recent_accuracy — this is the difficulty-aware
    part of the formula, not accuracy alone."""
    doing_fine_on_hard = score_weakness_priority(
        _profile(difficulty_accuracy={"easy": 50.0, "medium": 90.0, "hard": 85.0})
    )
    failing_hard = score_weakness_priority(
        _profile(difficulty_accuracy={"easy": 50.0, "medium": 20.0, "hard": 10.0})
    )
    assert failing_hard > doing_fine_on_hard


def test_score_weakness_priority_time_inefficiency_is_normalized_as_a_ratio():
    slow_recently = score_weakness_priority(_profile(avg_time_seconds=30.0, recent_avg_time_seconds=90.0))
    same_pace = score_weakness_priority(_profile(avg_time_seconds=30.0, recent_avg_time_seconds=30.0))
    assert slow_recently > same_pace


def test_score_weakness_priority_regressing_topic_scores_higher_than_improving_one():
    """Checklist C/D: improving -> priority should be lower than a
    regressing topic with the same current accuracy."""
    improving = score_weakness_priority(_profile(recent_accuracy=60.0, older_accuracy=30.0, trend=30.0))
    regressing = score_weakness_priority(_profile(recent_accuracy=60.0, older_accuracy=90.0, trend=-30.0))
    assert regressing > improving


# ---------------------------------------------------------------------
# _reinforcement_difficulty_mix
# ---------------------------------------------------------------------

def test_reinforcement_mix_skews_toward_the_weakest_difficulty_tier():
    profile = _profile(difficulty_accuracy={"easy": 90.0, "medium": 55.0, "hard": 25.0})
    mix = _reinforcement_difficulty_mix(profile)
    assert mix["hard"] > mix["medium"] > mix["easy"]
    assert round(sum(mix.values()), 6) == 1.0


def test_reinforcement_mix_falls_back_to_default_with_no_difficulty_data():
    from app.analytics.mastery import DEFAULT_DIFFICULTY_MIX
    mix = _reinforcement_difficulty_mix(_profile(difficulty_accuracy={}))
    assert mix == DEFAULT_DIFFICULTY_MIX


# ---------------------------------------------------------------------
# Pool allocation
# ---------------------------------------------------------------------

def test_has_sufficient_subject_evidence_floor():
    below = {"a": _profile(total_attempted=MIN_ATTEMPTS_FOR_ADAPTIVE_SUBJECT - 1)}
    at = {"a": _profile(total_attempted=MIN_ATTEMPTS_FOR_ADAPTIVE_SUBJECT)}
    assert _has_sufficient_subject_evidence(below) is False
    assert _has_sufficient_subject_evidence(at) is True


def test_allocate_practice_pools_uses_baseline_for_a_brand_new_student():
    """Checklist A: brand-new student -> baseline/random strategy."""
    profiles: dict = {}
    slices, strategy = allocate_practice_pools(30, profiles, {"Mechanics": "Physics I", "Optics": "Physics II"})
    assert strategy == "baseline"
    pools_used = {s["pool"] for s in slices}
    assert pools_used <= {"exploration", "coverage", "light_targeting"}


def test_allocate_practice_pools_uses_adaptive_once_enough_evidence_exists():
    profiles = {"Mechanics": _profile(topic="Mechanics", total_attempted=MIN_ATTEMPTS_FOR_ADAPTIVE_SUBJECT)}
    slices, strategy = allocate_practice_pools(30, profiles, {"Mechanics": "Physics I"})
    assert strategy == "adaptive"


def test_adaptive_pools_give_the_weak_topic_more_questions_than_a_strong_one():
    """Checklist B: weak topic gets higher representation."""
    profiles = {
        "Mechanics": _profile(topic="Mechanics", recent_accuracy=30.0, recent_mistake_count=4),
        "Optics": _profile(topic="Optics", recent_accuracy=90.0, recent_mistake_count=0),
    }
    topics_by_name = {"Mechanics": "Physics I", "Optics": "Physics II"}
    slices = _allocate_adaptive_pools(30, profiles, topics_by_name)

    mechanics_count = sum(s["count"] for s in slices if s["topic"] == "Mechanics")
    optics_count = sum(s["count"] for s in slices if s["topic"] == "Optics")
    assert mechanics_count > optics_count


def test_adaptive_pools_redistribute_an_empty_pools_budget_to_exploration():
    """No strong topics yet and no recent mistakes — those two pools'
    budgets must not simply vanish."""
    profiles = {"Mechanics": _profile(topic="Mechanics", recent_accuracy=50.0, recent_mistake_count=0)}
    total = 20
    slices = _allocate_adaptive_pools(total, profiles, {"Mechanics": "Physics I"})
    assert sum(s["count"] for s in slices) == total


def test_baseline_pools_sum_to_the_requested_total():
    slices = _allocate_baseline_pools(30, {}, {"Mechanics": "Physics I", "Optics": "Physics II"})
    assert sum(s["count"] for s in slices) == 30


# ---------------------------------------------------------------------
# _draw_with_fallback_expansion — tiered widening + logged repeat fallback
# ---------------------------------------------------------------------

def _candidates_by_tier(tier_results: dict[tuple, list]):
    """Monkeypatch target for app.analytics.adaptive_practice._candidates
    — tier_results keyed by (chapter, topic, difficulty)."""
    def fake_candidates(db, *, standard, subject, chapter, topic, difficulty, exclude_question_ids=None):
        pool = tier_results.get((chapter, topic, difficulty), [])
        excluded = set(exclude_question_ids or [])
        return [q for q in pool if q.id not in excluded]
    return fake_candidates


def test_draw_prefers_the_exact_tier_when_it_has_enough_unseen_supply(monkeypatch):
    exact_tier_questions = [_question() for _ in range(5)]
    monkeypatch.setattr(
        "app.analytics.adaptive_practice._candidates",
        _candidates_by_tier({("Ch1", "Mechanics", "medium"): exact_tier_questions}),
    )
    result = _draw_with_fallback_expansion(
        MagicMock(), standard="11th", subject="Physics", chapter="Ch1", topic="Mechanics", difficulty="medium",
        count=3, exclude_question_ids=[], seen_question_ids=set(), context="test",
    )
    assert len(result) == 3
    assert all(q in exact_tier_questions for q in result)


def test_draw_expands_to_chapter_then_subject_when_the_exact_topic_is_short():
    """Checklist G: insufficient questions in the weak topic -> fallback
    expansion, widening scope before ever repeating."""
    topic_q = [_question()]  # only 1 in the exact topic
    chapter_extra = [_question() for _ in range(2)]  # 2 more once chapter-widened
    import app.analytics.adaptive_practice as ap

    original = ap._candidates
    tier_map = {
        ("Ch1", "Mechanics", "medium"): topic_q,
        ("Ch1", None, "medium"): topic_q + chapter_extra,
    }
    ap._candidates = _candidates_by_tier(tier_map)
    try:
        result = _draw_with_fallback_expansion(
            MagicMock(), standard="11th", subject="Physics", chapter="Ch1", topic="Mechanics", difficulty="medium",
            count=3, exclude_question_ids=[], seen_question_ids=set(), context="test",
        )
    finally:
        ap._candidates = original

    assert len(result) == 3
    assert {q.id for q in result} == {q.id for q in topic_q + chapter_extra}


def test_draw_falls_back_to_a_repeat_only_as_the_last_resort():
    unseen_q = _question()
    seen_q = _question()
    import app.analytics.adaptive_practice as ap

    original = ap._candidates
    # Every tier returns the same tiny 2-question pool — nothing new to
    # expand into, so this must end in the logged repeat fallback.
    ap._candidates = _candidates_by_tier({
        ("Ch1", "Mechanics", "medium"): [unseen_q, seen_q],
        ("Ch1", None, "medium"): [unseen_q, seen_q],
        (None, None, "medium"): [unseen_q, seen_q],
        (None, None, None): [unseen_q, seen_q],
    })
    try:
        result = _draw_with_fallback_expansion(
            MagicMock(), standard="11th", subject="Physics", chapter="Ch1", topic="Mechanics", difficulty="medium",
            count=2, exclude_question_ids=[], seen_question_ids={seen_q.id}, context="test",
        )
    finally:
        ap._candidates = original

    assert {q.id for q in result} == {unseen_q.id, seen_q.id}


def test_draw_raises_when_even_every_tier_and_every_repeat_is_exhausted():
    import app.analytics.adaptive_practice as ap
    original = ap._candidates
    ap._candidates = _candidates_by_tier({})  # nothing anywhere
    try:
        with pytest.raises(InsufficientQuestionsError):
            _draw_with_fallback_expansion(
                MagicMock(), standard="11th", subject="Physics", chapter=None, topic=None, difficulty=None,
                count=5, exclude_question_ids=[], seen_question_ids=set(), context="test",
            )
    finally:
        ap._candidates = original


# ---------------------------------------------------------------------
# select_adaptive_practice_questions — duplicate prevention across pools
# ---------------------------------------------------------------------

def test_select_adaptive_practice_questions_never_duplicates_across_pools(monkeypatch):
    """Checklist F: a question eligible for two pools (e.g. a weak topic
    that also had a recent mistake) must only ever be selected once."""
    shared_question = _question()  # would be eligible for both weak + recent_mistakes pools
    other_questions = [_question() for _ in range(20)]

    monkeypatch.setattr(
        "app.analytics.adaptive_practice._list_approved_topics",
        lambda db, standard, subject, chapter: {"Mechanics": "Physics I", "Optics": "Physics II"},
    )
    monkeypatch.setattr(
        "app.analytics.adaptive_practice.compute_topic_performance_profile",
        lambda db, sid, subject, topic, chapter, seen, **kwargs: _profile(
            topic=topic, total_attempted=MIN_ATTEMPTS_FOR_ADAPTIVE_SUBJECT,
            recent_accuracy=30.0, recent_mistake_count=3,
        ),
    )

    call_log = []

    def fake_draw(db, *, standard, subject, chapter, topic, difficulty, count, exclude_question_ids, seen_question_ids, context):
        call_log.append((topic, count, list(exclude_question_ids)))
        # Always offer the SAME shared_question first, plus enough unique
        # filler — but never one already excluded (mirrors real exposure
        # rules: once picked, a question can't be picked again).
        pool = [shared_question] + other_questions
        available = [q for q in pool if q.id not in set(exclude_question_ids)]
        return available[:count]

    monkeypatch.setattr("app.analytics.adaptive_practice._draw_with_fallback_expansion", fake_draw)

    selected, debug = select_adaptive_practice_questions(
        MagicMock(), uuid.uuid4(), "11th", "Physics", 10, seen_question_ids=set(),
    )

    ids = [q.id for q in selected]
    assert len(ids) == len(set(ids)), "duplicate question selected across pools"
    assert len(selected) == 10


def test_select_adaptive_practice_questions_tops_up_when_pools_underfill(monkeypatch):
    monkeypatch.setattr(
        "app.analytics.adaptive_practice._list_approved_topics", lambda db, standard, subject, chapter: {}
    )
    monkeypatch.setattr(
        "app.analytics.adaptive_practice.allocate_practice_pools",
        lambda count, profiles, topics, **kwargs: ([], "baseline"),
    )
    topup_questions = [_question() for _ in range(5)]
    monkeypatch.setattr(
        "app.analytics.adaptive_practice._draw_with_fallback_expansion",
        lambda *a, **kw: topup_questions[: kw["count"]],
    )

    selected, debug = select_adaptive_practice_questions(MagicMock(), uuid.uuid4(), "11th", "Physics", 5, set())
    assert len(selected) == 5
    assert any(p["pool"] == "topup" for p in debug["pools"])


# ---------------------------------------------------------------------
# Adaptive Engine config threading (ADMIN_PANEL_BUILD.md Phase 10): an
# admin-supplied engine_config dict must actually change the outcome —
# the spec's own "done when" bar for that phase.
# ---------------------------------------------------------------------


def test_allocate_practice_pools_uses_custom_weights_over_shipped_defaults():
    profiles = {"Mechanics": _profile(total_attempted=MIN_ATTEMPTS_FOR_ADAPTIVE_SUBJECT)}
    topics_by_name = {"Mechanics": "Physics I"}

    default_slices, _ = allocate_practice_pools(100, profiles, topics_by_name)
    custom_slices, _ = allocate_practice_pools(
        100, profiles, topics_by_name,
        adaptive_weights={"weak": 0.0, "recent_mistakes": 0.0, "exploration": 1.0, "maintenance": 0.0},
    )

    default_pools = {s["pool"] for s in default_slices}
    custom_pools = {s["pool"] for s in custom_slices}
    assert "weak" in default_pools  # shipped default sends most of the budget to "weak"
    assert "weak" not in custom_pools  # custom weights zeroed it out entirely


def test_has_sufficient_subject_evidence_respects_custom_threshold():
    profiles = {"Mechanics": _profile(total_attempted=5)}
    assert _has_sufficient_subject_evidence(profiles) is False  # below the shipped default of 20
    assert _has_sufficient_subject_evidence(profiles, min_adaptive_subject=5) is True


def test_select_adaptive_practice_questions_engine_config_changes_strategy(monkeypatch):
    """A lower min_attempts_for_adaptive_subject in engine_config flips a
    thin-evidence student from 'baseline' to 'adaptive' strategy —
    measurably changing what generate_test would persist, matching the
    Adaptive Engine phase's own 'done when' criterion."""
    monkeypatch.setattr(
        "app.analytics.adaptive_practice._list_approved_topics",
        lambda db, standard, subject, chapter: {"Mechanics": "Physics I"},
    )
    monkeypatch.setattr(
        "app.analytics.adaptive_practice.compute_topic_performance_profile",
        lambda db, sid, subject, topic, chapter, seen, **kwargs: _profile(
            topic=topic, total_attempted=5, has_sufficient_confidence=True,
        ),
    )
    monkeypatch.setattr(
        "app.analytics.adaptive_practice._draw_with_fallback_expansion",
        lambda db, **kw: [_question() for _ in range(kw["count"])],
    )

    _, debug_default = select_adaptive_practice_questions(MagicMock(), uuid.uuid4(), "11th", "Physics", 10, set())
    _, debug_custom = select_adaptive_practice_questions(
        MagicMock(), uuid.uuid4(), "11th", "Physics", 10, set(),
        engine_config={"min_attempts_for_adaptive_subject": 5},
    )

    assert debug_default["strategy"] == "baseline"  # 5 attempts < shipped default floor of 20
    assert debug_custom["strategy"] == "adaptive"  # 5 attempts >= the admin-lowered floor of 5
