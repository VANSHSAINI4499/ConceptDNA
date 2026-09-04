"""Coverage for the diagnostic-generation difficulty fallback (real bug:
"Need 2 approved question(s) for subject='Botany' ... difficulty='hard',
only 1 available" — Botany/Zoology only ever had 1 approved hard question
each, so the old exact-per-bucket _select_questions calls failed the whole
diagnostic for those subjects). _allocate_counts_with_fallback is pure
(no DB) so the allocation math itself is tested directly; DB-aware
selection is covered separately via mocked query chains.
"""

import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.tests.service import (
    DIAGNOSTIC_DIFFICULTY_MIX,
    InsufficientQuestionsError,
    _allocate_counts_with_fallback,
    _allocate_with_fallback,
)


def test_allocate_counts_matches_plain_bucket_split_when_supply_is_ample():
    counts = _allocate_counts_with_fallback(10, DIAGNOSTIC_DIFFICULTY_MIX, {"easy": 100, "medium": 100, "hard": 100})
    assert counts == {"easy": 4, "medium": 4, "hard": 2}
    assert sum(counts.values()) == 10


def test_allocate_counts_falls_back_when_hard_bucket_is_short_real_botany_case():
    """The exact real scenario: diagnostic wants easy=4/medium=4/hard=2 out
    of 10, but the subject (Botany, Zoology) only has 1 approved hard
    question. Total must still be exactly 10 — the shortfall must be
    redistributed, never dropped."""
    counts = _allocate_counts_with_fallback(10, DIAGNOSTIC_DIFFICULTY_MIX, {"easy": 1000, "medium": 1000, "hard": 1})
    assert sum(counts.values()) == 10
    assert counts["hard"] == 1  # used everything available, never more
    assert counts["easy"] + counts["medium"] == 9


def test_allocate_counts_uses_the_readme_example_exactly():
    """Pinned to the exact worked example: total=10, desired hard=2/
    medium=5/easy=3, only 1 hard available -> hard=1/medium=6/easy=3.
    Deterministic (no randomness in the count math, only in which
    questions get sampled afterward), so this is safe to pin exactly."""
    counts = _allocate_counts_with_fallback(
        10, {"hard": 0.2, "medium": 0.5, "easy": 0.3}, {"hard": 1, "medium": 1000, "easy": 1000}
    )
    assert counts == {"hard": 1, "medium": 6, "easy": 3}


def test_allocate_counts_fails_honestly_when_subject_lacks_total_supply():
    """If a subject genuinely doesn't have `total` approved questions
    across ALL difficulties combined, the shortfall is real — the pure
    allocator returns less than requested and the DB-aware wrapper (tested
    below) is the one that turns that into InsufficientQuestionsError."""
    counts = _allocate_counts_with_fallback(10, DIAGNOSTIC_DIFFICULTY_MIX, {"easy": 2, "medium": 2, "hard": 1})
    assert sum(counts.values()) == 5  # only 5 approved questions exist for this subject at all


def test_allocate_counts_never_allocates_more_than_available_per_bucket():
    counts = _allocate_counts_with_fallback(10, DIAGNOSTIC_DIFFICULTY_MIX, {"easy": 3, "medium": 100, "hard": 0})
    assert counts["easy"] <= 3
    assert counts["hard"] == 0
    assert sum(counts.values()) == 10


def _fake_question():
    return SimpleNamespace(id=uuid.uuid4())


def _mock_db_with_pools(pools: dict[str, list]):
    """Builds a db mock whose .query(...).filter(...).all() returns the
    pool matching whichever difficulty was filtered for — mirrors how
    _candidates builds its query, without touching a real database."""
    db = MagicMock()

    def query_side_effect(*_args, **_kwargs):
        query_mock = MagicMock()
        query_mock.filter.return_value = query_mock
        state = {"difficulty": None}

        def filter_side_effect(*criteria):
            for c in criteria:
                right = getattr(c, "right", None)
                value = getattr(right, "value", None)
                col_name = getattr(getattr(c, "left", None), "name", None)
                if col_name == "difficulty" and value is not None:
                    state["difficulty"] = value
            return query_mock

        query_mock.filter.side_effect = filter_side_effect
        query_mock.all.side_effect = lambda: pools.get(state["difficulty"], [])
        return query_mock

    db.query.side_effect = query_side_effect
    return db


def test_allocate_with_fallback_returns_exactly_total_questions_no_duplicates_botany_zoology_case():
    """End-to-end (still DB-mocked, not a real DB) reproduction of the
    reported Botany/Zoology failure: exactly 1 approved hard question,
    plenty of easy/medium. Must succeed with exactly 10 distinct
    questions, never raise."""
    pools = {"easy": [_fake_question() for _ in range(50)], "medium": [_fake_question() for _ in range(50)], "hard": [_fake_question()]}
    db = _mock_db_with_pools(pools)

    selected = _allocate_with_fallback(db, standard="11th", subject="Botany", mix=DIAGNOSTIC_DIFFICULTY_MIX, total=10)

    assert len(selected) == 10
    assert len({q.id for q in selected}) == 10  # no duplicate question IDs
    assert pools["hard"][0] in selected  # the one available hard question was used


def test_allocate_with_fallback_raises_when_subject_truly_lacks_supply():
    pools = {"easy": [_fake_question() for _ in range(2)], "medium": [_fake_question() for _ in range(2)], "hard": []}
    db = _mock_db_with_pools(pools)

    with pytest.raises(InsufficientQuestionsError):
        _allocate_with_fallback(db, standard="11th", subject="Botany", mix=DIAGNOSTIC_DIFFICULTY_MIX, total=10)
