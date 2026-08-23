"""Unit coverage for the quota-awareness layer — pure/mocked, no DB, no
real network or sleeps.
"""

import pytest
from google.genai.errors import ClientError, ServerError

from app.ai_pipeline import quota_guard
from app.ai_pipeline.quota_guard import (
    QuotaCircuitBreaker,
    QuotaExceededError,
    call_with_classification,
    classify_error,
)


def _quota_error():
    return ClientError(429, {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": "x"}})


def _permanent_error():
    return ClientError(400, {"error": {"code": 400, "status": "INVALID_ARGUMENT", "message": "x"}})


def _transient_error():
    return ServerError(503, {"error": {"code": 503, "status": "UNAVAILABLE", "message": "x"}})


def test_classify_quota_error():
    assert classify_error(_quota_error()) == "quota"


def test_classify_permanent_client_error():
    assert classify_error(_permanent_error()) == "permanent"


def test_classify_transient_server_error():
    assert classify_error(_transient_error()) == "transient"


def test_classify_unknown_exception_defaults_to_transient():
    """Anything that never reached a structured Gemini response (network
    error, timeout) is the safest default to treat as transient, not a
    permanent hard-fail."""
    assert classify_error(ConnectionError("boom")) == "transient"


# --- QuotaCircuitBreaker ---

def test_circuit_breaker_trips_after_threshold_consecutive_quota_failures():
    cb = QuotaCircuitBreaker(threshold=3)
    assert cb.is_tripped() is False
    cb.record_quota_failure()
    cb.record_quota_failure()
    assert cb.is_tripped() is False
    cb.record_quota_failure()
    assert cb.is_tripped() is True


def test_circuit_breaker_success_resets_the_streak():
    cb = QuotaCircuitBreaker(threshold=3)
    cb.record_quota_failure()
    cb.record_quota_failure()
    cb.record_success_or_non_quota_outcome()
    cb.record_quota_failure()
    cb.record_quota_failure()
    assert cb.is_tripped() is False  # only 2 consecutive since the reset


def test_circuit_breaker_reset_clears_tripped_state():
    cb = QuotaCircuitBreaker(threshold=1)
    cb.record_quota_failure()
    assert cb.is_tripped() is True
    cb.reset()
    assert cb.is_tripped() is False


# --- call_with_classification ---

def test_call_with_classification_retries_transient_then_succeeds(monkeypatch):
    monkeypatch.setattr(quota_guard.time, "sleep", lambda _s: None)
    calls = {"n": 0}

    def flaky():
        calls["n"] += 1
        if calls["n"] < 2:
            raise _transient_error()
        return "ok"

    result = call_with_classification(flaky, max_transient_retries=2)
    assert result == "ok"
    assert calls["n"] == 2


def test_call_with_classification_quota_raises_immediately_and_trips_breaker(monkeypatch):
    monkeypatch.setattr(quota_guard.time, "sleep", lambda _s: None)
    cb = QuotaCircuitBreaker(threshold=1)
    calls = {"n": 0}

    def always_quota():
        calls["n"] += 1
        raise _quota_error()

    with pytest.raises(QuotaExceededError):
        call_with_classification(always_quota, circuit_breaker=cb)

    assert calls["n"] == 1  # not retried
    assert cb.is_tripped() is True


def test_call_with_classification_permanent_raises_immediately_original_type(monkeypatch):
    monkeypatch.setattr(quota_guard.time, "sleep", lambda _s: None)
    calls = {"n": 0}

    def always_permanent():
        calls["n"] += 1
        raise _permanent_error()

    with pytest.raises(ClientError):
        call_with_classification(always_permanent)

    assert calls["n"] == 1


def test_call_with_classification_success_resets_circuit_breaker(monkeypatch):
    monkeypatch.setattr(quota_guard.time, "sleep", lambda _s: None)
    cb = QuotaCircuitBreaker(threshold=3)
    cb.record_quota_failure()
    cb.record_quota_failure()

    call_with_classification(lambda: "ok", circuit_breaker=cb)

    cb.record_quota_failure()
    cb.record_quota_failure()
    assert cb.is_tripped() is False  # streak was reset by the success in between
