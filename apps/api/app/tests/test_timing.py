"""Unit coverage for Phase 7's server-authoritative test timer
(app/tests/service.py). Same MagicMock/SimpleNamespace, no-real-DB style as
app/tests/test_submission_flow.py.
"""

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.tests.service import (
    NEET_SECONDS_PER_QUESTION,
    AttemptExpiredError,
    _duration_seconds,
    attempt_expires_at,
    attempt_remaining_seconds,
    submit_answer,
)


def test_duration_seconds_matches_real_neet_mock_pace():
    # 180 questions at NEET's real 200-minute mock format should land
    # almost exactly on 200 minutes (12000s) — only rounding slack.
    assert abs(_duration_seconds(180) - 200 * 60) <= 1


def test_duration_seconds_scales_with_question_count():
    assert _duration_seconds(40) == round(40 * NEET_SECONDS_PER_QUESTION)


def test_duration_seconds_uses_admin_override_when_set():
    """ADMIN_PANEL_BUILD.md Phase 12: app/platform_settings' admin-configured
    default_test_seconds_per_question, when set, overrides the real NEET
    pace constant for every future test — a real, measurable effect."""
    db = MagicMock()
    settings_row = SimpleNamespace(default_test_seconds_per_question=100.0)
    db.query.return_value.first.return_value = settings_row

    assert _duration_seconds(40, db) == round(40 * 100.0)


def test_duration_seconds_falls_back_to_neet_pace_when_no_override_saved():
    db = MagicMock()
    settings_row = SimpleNamespace(default_test_seconds_per_question=None)
    db.query.return_value.first.return_value = settings_row

    assert _duration_seconds(40, db) == round(40 * NEET_SECONDS_PER_QUESTION)


def _attempt(duration_seconds, started_at):
    test = SimpleNamespace(config={"duration_seconds": duration_seconds} if duration_seconds is not None else {})
    return SimpleNamespace(id=uuid.uuid4(), started_at=started_at, test=test)


def test_attempt_expires_at_none_for_legacy_test_without_duration():
    attempt = _attempt(None, datetime.now(timezone.utc))
    assert attempt_expires_at(attempt) is None
    assert attempt_remaining_seconds(attempt) is None


def test_attempt_expires_at_computed_from_start_plus_duration():
    start = datetime.now(timezone.utc)
    attempt = _attempt(600, start)
    assert attempt_expires_at(attempt) == start + timedelta(seconds=600)


def test_attempt_remaining_seconds_counts_down():
    start = datetime.now(timezone.utc) - timedelta(seconds=100)
    attempt = _attempt(600, start)
    remaining = attempt_remaining_seconds(attempt)
    assert 495 <= remaining <= 500  # ~500s left; small slack for test execution time


def test_attempt_remaining_seconds_floors_at_zero_never_negative():
    start = datetime.now(timezone.utc) - timedelta(seconds=10_000)
    attempt = _attempt(600, start)
    assert attempt_remaining_seconds(attempt) == 0


def test_submit_answer_rejects_after_expiry():
    start = datetime.now(timezone.utc) - timedelta(seconds=10_000)
    attempt = _attempt(600, start)
    db = MagicMock()

    with pytest.raises(AttemptExpiredError):
        submit_answer(db, attempt, uuid.uuid4(), None, None)

    # No partial write on a rejected, expired submission.
    db.add.assert_not_called()
    db.commit.assert_not_called()


def test_submit_answer_allowed_before_expiry():
    attempt = _attempt(600, datetime.now(timezone.utc))
    db = MagicMock()
    db.query.return_value.filter_by.return_value.first.return_value = None  # no existing answer row

    submit_answer(db, attempt, uuid.uuid4(), None, None)

    db.commit.assert_called_once()


def test_submit_answer_allowed_when_untimed_legacy_test():
    attempt = _attempt(None, datetime.now(timezone.utc) - timedelta(days=1))
    db = MagicMock()
    db.query.return_value.filter_by.return_value.first.return_value = None

    submit_answer(db, attempt, uuid.uuid4(), None, None)

    db.commit.assert_called_once()
