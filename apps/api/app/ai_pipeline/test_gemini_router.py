"""Unit coverage for generate_with_fallback: the ServerError/transient-retry
fix (a real bug found live — 503 UNAVAILABLE bypassed the entire fallback
chain because ServerError is a sibling of ClientError, not a subclass, so
it was never caught) and the per-(key, model) cooldown mechanism (a real
100-question audit run measured 1,326 AI HTTP attempts for ~165 successful
calls, most of the excess spent re-discovering the same dead/exhausted
models from scratch on every single call). genai.Client is monkeypatched
so these run with no real network calls and no real sleeps.
"""

import time
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from google.genai.errors import ClientError, ServerError

from app.ai_pipeline import gemini_router
from app.ai_pipeline.gemini_router import GeminiKeyPool, ModelCooldownTracker, generate_with_fallback


def _client_error(code, status):
    return ClientError(code, {"error": {"code": code, "status": status, "message": "test"}})


def _server_error(code=503, status="UNAVAILABLE"):
    return ServerError(code, {"error": {"code": code, "status": status, "message": "test"}})


def _fake_response():
    return SimpleNamespace(parsed=None, usage_metadata=SimpleNamespace(
        prompt_token_count=1, candidates_token_count=1, thoughts_token_count=0,
    ))


@pytest.fixture(autouse=True)
def _no_real_sleep(monkeypatch):
    # These tests exercise real backoff logic (attempt counting, which
    # error triggers it) without actually waiting.
    monkeypatch.setattr(gemini_router.time, "sleep", lambda _seconds: None)


@pytest.fixture(autouse=True)
def _no_usage_tracking(monkeypatch):
    # stage=None already disables this in the real call, but be explicit
    # and avoid any accidental DB touch from a test.
    monkeypatch.setattr(gemini_router, "_record_usage_event", lambda **kwargs: None)


@pytest.fixture(autouse=True)
def _fresh_default_cooldown_tracker():
    # The 4 pre-existing tests above (and any test that doesn't pass its
    # own cooldown_tracker) implicitly use the process-wide singleton via
    # get_default_cooldown_tracker() — reset it before every test so no
    # cooldown state leaks between tests that happen to reuse a model name
    # like "model-a".
    gemini_router.get_default_cooldown_tracker().reset()
    yield
    gemini_router.get_default_cooldown_tracker().reset()


def _patch_client(monkeypatch, side_effects):
    """side_effects: list of either an Exception instance (raised) or a
    plain value (returned) for successive generate_content calls, in
    order, regardless of which model/client instance calls it."""
    call_log = []
    it = iter(side_effects)

    def fake_generate_content(*, model, contents, config):
        call_log.append(model)
        outcome = next(it)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome

    fake_models = MagicMock()
    fake_models.generate_content.side_effect = fake_generate_content
    fake_client = MagicMock()
    fake_client.models = fake_models
    monkeypatch.setattr(gemini_router.genai, "Client", lambda api_key: fake_client)
    return call_log


def test_server_error_is_caught_and_falls_back_to_next_model_after_local_retries(monkeypatch):
    """The core bug fix: a 503 (ServerError) on model 1 must not kill the
    whole call — it gets bounded local retries, then falls through to
    model 2, which succeeds."""
    call_log = _patch_client(
        monkeypatch,
        [_server_error(), _server_error(), _server_error(), _fake_response()],
    )
    pool = GeminiKeyPool(["fake-key"])

    response, model_used = generate_with_fallback(
        ["model-a", "model-b"], contents="x", config=None, key_pool=pool,
    )

    assert model_used == "model-b"
    # model-a: 1 initial + TRANSIENT_MAX_RETRIES(2) local retries = 3 calls, then model-b succeeds.
    assert call_log == ["model-a", "model-a", "model-a", "model-b"]


def test_quota_error_falls_back_immediately_without_local_retry(monkeypatch):
    """429 must NOT get the transient backoff-retry treatment — it should
    fall back to the next model on the very first failure."""
    call_log = _patch_client(
        monkeypatch,
        [_client_error(429, "RESOURCE_EXHAUSTED"), _fake_response()],
    )
    pool = GeminiKeyPool(["fake-key"])

    response, model_used = generate_with_fallback(
        ["model-a", "model-b"], contents="x", config=None, key_pool=pool,
    )

    assert model_used == "model-b"
    assert call_log == ["model-a", "model-b"]  # no retry on model-a


def test_permanent_client_error_raises_immediately_no_fallback(monkeypatch):
    """A genuine bad-request-style ClientError (not quota, not 404, not a
    ServerError) must raise immediately — never silently fall back or
    retry a request that will just fail the same way again."""
    call_log = _patch_client(monkeypatch, [_client_error(400, "INVALID_ARGUMENT")])
    pool = GeminiKeyPool(["fake-key"])

    with pytest.raises(ClientError):
        generate_with_fallback(["model-a", "model-b"], contents="x", config=None, key_pool=pool)

    assert call_log == ["model-a"]  # never tried model-b


def test_transient_error_exhausting_all_retries_and_all_models_raises_the_server_error(monkeypatch):
    total_calls = 2 * (gemini_router.TRANSIENT_MAX_RETRIES + 1)  # 2 models, each retried to exhaustion
    call_log = _patch_client(monkeypatch, [_server_error() for _ in range(total_calls)])
    pool = GeminiKeyPool(["fake-key"])

    with pytest.raises(ServerError):
        generate_with_fallback(["model-a", "model-b"], contents="x", config=None, key_pool=pool)

    assert len(call_log) == total_calls


# ============================================================================
# Cooldown mechanism (Memory.md) — a real 100-question audit run measured
# 1,326 AI HTTP attempts for ~165 successful calls; most of the excess was
# every single call independently re-discovering the same handful of
# dead/exhausted models from scratch. These tests cover the fix: a
# per-(api_key, model) cooldown cache that skips known-bad pairs (no HTTP
# attempt) for a configurable window, without changing which errors
# trigger fallback, the 503 retry logic, the configured model order, or
# ever manufacturing a failure when every model happens to be cooling down.
# ============================================================================

def test_unavailable_model_skipped_during_cooldown_then_retried_after_expiry(monkeypatch):
    tracker = ModelCooldownTracker()
    pool = GeminiKeyPool(["fake-key"])

    # Call 1: model-a is 404 unavailable-for-key, model-b succeeds.
    call_log = _patch_client(monkeypatch, [_client_error(404, "NOT_FOUND"), _fake_response()])
    _, model_used = generate_with_fallback(
        ["model-a", "model-b"], contents="x", config=None, key_pool=pool, cooldown_tracker=tracker,
    )
    assert model_used == "model-b"
    assert call_log == ["model-a", "model-b"]

    # Call 2, still within the cooldown window: model-a must be skipped
    # entirely — zero HTTP attempts against it.
    call_log_2 = _patch_client(monkeypatch, [_fake_response()])
    _, model_used = generate_with_fallback(
        ["model-a", "model-b"], contents="x", config=None, key_pool=pool, cooldown_tracker=tracker,
    )
    assert model_used == "model-b"
    assert call_log_2 == ["model-b"]  # model-a never attempted this call

    # Fast-forward past the (default 3600s) unavailable cooldown window —
    # model-a must become eligible (and get attempted) again.
    real_monotonic = time.monotonic
    monkeypatch.setattr(gemini_router.time, "monotonic", lambda: real_monotonic() + 3700)
    call_log_3 = _patch_client(monkeypatch, [_fake_response()])
    _, model_used = generate_with_fallback(
        ["model-a", "model-b"], contents="x", config=None, key_pool=pool, cooldown_tracker=tracker,
    )
    assert model_used == "model-a"
    assert call_log_3 == ["model-a"]  # model-a was actually retried, not skipped


def test_quota_exhausted_model_skipped_during_cooldown_then_retried_after_expiry(monkeypatch):
    tracker = ModelCooldownTracker()
    pool = GeminiKeyPool(["fake-key"])

    call_log = _patch_client(monkeypatch, [_client_error(429, "RESOURCE_EXHAUSTED"), _fake_response()])
    _, model_used = generate_with_fallback(
        ["model-a", "model-b"], contents="x", config=None, key_pool=pool, cooldown_tracker=tracker,
    )
    assert model_used == "model-b"
    assert call_log == ["model-a", "model-b"]

    call_log_2 = _patch_client(monkeypatch, [_fake_response()])
    _, model_used = generate_with_fallback(
        ["model-a", "model-b"], contents="x", config=None, key_pool=pool, cooldown_tracker=tracker,
    )
    assert call_log_2 == ["model-b"]  # model-a skipped, still within the (default 60s) quota cooldown

    # Fast-forward past the quota cooldown — model-a eligible again.
    real_monotonic = time.monotonic
    monkeypatch.setattr(gemini_router.time, "monotonic", lambda: real_monotonic() + 65)
    call_log_3 = _patch_client(monkeypatch, [_fake_response()])
    _, model_used = generate_with_fallback(
        ["model-a", "model-b"], contents="x", config=None, key_pool=pool, cooldown_tracker=tracker,
    )
    assert model_used == "model-a"
    assert call_log_3 == ["model-a"]


def test_cooldown_is_keyed_by_api_key_and_model_not_shared_across_keys():
    tracker = ModelCooldownTracker()
    tracker.mark_cooldown("key-A", "model-x", 3600)

    assert tracker.is_cooling_down("key-A", "model-x") is True
    assert tracker.is_cooling_down("key-B", "model-x") is False  # different key, unaffected
    assert tracker.is_cooling_down("key-A", "model-y") is False  # different model, unaffected


def test_cooldown_on_one_key_does_not_affect_a_different_key_end_to_end(monkeypatch):
    """Router-level version of the keying test: exhausting model-a for
    key-A must not skip model-a when the pool later serves key-B."""
    tracker = ModelCooldownTracker()

    # key-A: model-a is unavailable, falls back to model-b.
    pool_a = GeminiKeyPool(["key-A"])
    call_log_a = _patch_client(monkeypatch, [_client_error(404, "NOT_FOUND"), _fake_response()])
    generate_with_fallback(["model-a", "model-b"], contents="x", config=None, key_pool=pool_a, cooldown_tracker=tracker)
    assert call_log_a == ["model-a", "model-b"]

    # key-B (a separate pool/key): model-a must still be attempted fresh —
    # its cooldown was recorded against key-A only.
    pool_b = GeminiKeyPool(["key-B"])
    call_log_b = _patch_client(monkeypatch, [_fake_response()])
    _, model_used = generate_with_fallback(
        ["model-a", "model-b"], contents="x", config=None, key_pool=pool_b, cooldown_tracker=tracker,
    )
    assert model_used == "model-a"
    assert call_log_b == ["model-a"]  # attempted, not skipped, on the different key


def test_transient_server_error_does_not_trigger_cooldown(monkeypatch):
    """503 handling must be completely untouched by the cooldown feature:
    a transient ServerError never calls mark_cooldown, so it never causes
    a model to be skipped on a later call — only quota/unavailable do."""
    tracker = ModelCooldownTracker()
    pool = GeminiKeyPool(["fake-key"])

    call_log = _patch_client(
        monkeypatch, [_server_error(), _server_error(), _server_error(), _fake_response()],
    )
    _, model_used = generate_with_fallback(
        ["model-a", "model-b"], contents="x", config=None, key_pool=pool, cooldown_tracker=tracker,
    )
    assert model_used == "model-b"
    # Same call count/order as the original ServerError test — cooldown adds nothing here.
    assert call_log == ["model-a", "model-a", "model-a", "model-b"]
    assert tracker.is_cooling_down("fake-key", "model-a") is False


def test_all_models_cooling_down_safety_valve_attempts_normally_instead_of_failing(monkeypatch):
    """If every model for the current key is already cooling down, the
    function must never deadlock or manufacture a failure — it ignores
    cooldown for that pass and attempts the configured models normally."""
    tracker = ModelCooldownTracker()
    tracker.mark_cooldown("fake-key", "model-a", 3600)
    tracker.mark_cooldown("fake-key", "model-b", 3600)
    pool = GeminiKeyPool(["fake-key"])

    call_log = _patch_client(monkeypatch, [_fake_response()])
    _, model_used = generate_with_fallback(
        ["model-a", "model-b"], contents="x", config=None, key_pool=pool, cooldown_tracker=tracker,
    )
    assert model_used == "model-a"
    assert call_log == ["model-a"]  # cooldown ignored entirely; first model tried and succeeded


def test_cooldown_settings_are_environment_configurable(monkeypatch):
    from app.core.config import Settings

    monkeypatch.setenv("GEMINI_MODEL_COOLDOWN_QUOTA_SECONDS", "123")
    monkeypatch.setenv("GEMINI_MODEL_COOLDOWN_UNAVAILABLE_SECONDS", "456")

    settings = Settings(database_url="x", supabase_url="x", supabase_service_role_key="x")

    assert settings.gemini_model_cooldown_quota_seconds == 123.0
    assert settings.gemini_model_cooldown_unavailable_seconds == 456.0


def test_cooldown_settings_have_the_documented_defaults():
    from app.core.config import Settings

    settings = Settings(database_url="x", supabase_url="x", supabase_service_role_key="x")

    assert settings.gemini_model_cooldown_unavailable_seconds == 3600.0
    assert settings.gemini_model_cooldown_quota_seconds == 60.0


def test_cross_call_memoization_across_many_calls_avoids_repeated_attempts(monkeypatch):
    """model-a is confirmed unavailable once, then must never be attempted
    again across many subsequent calls within the cooldown window — proves
    the memoization actually reduces attempt COUNT, not just per-call."""
    tracker = ModelCooldownTracker()
    pool = GeminiKeyPool(["fake-key"])
    all_calls: list[str] = []

    def fake_generate_content(*, model, contents, config):
        all_calls.append(model)
        if model == "model-a":
            raise _client_error(404, "NOT_FOUND")
        return _fake_response()

    fake_models = MagicMock()
    fake_models.generate_content.side_effect = fake_generate_content
    fake_client = MagicMock()
    fake_client.models = fake_models
    monkeypatch.setattr(gemini_router.genai, "Client", lambda api_key: fake_client)

    for _ in range(5):
        _, model_used = generate_with_fallback(
            ["model-a", "model-b"], contents="x", config=None, key_pool=pool, cooldown_tracker=tracker,
        )
        assert model_used == "model-b"

    assert all_calls.count("model-a") == 1  # only ever attempted on the very first call
    assert all_calls.count("model-b") == 5


def test_extraction_style_call_with_fresh_tracker_behaves_as_before(monkeypatch):
    """No cooldown state involved (fresh tracker, nothing marked) — a
    plain success on the first model, matching pre-cooldown-feature
    behavior exactly. Stands in for gemini_extraction_models, which shares
    this same generate_with_fallback function unmodified."""
    tracker = ModelCooldownTracker()
    pool = GeminiKeyPool(["fake-key"])
    call_log = _patch_client(monkeypatch, [_fake_response()])

    _, model_used = generate_with_fallback(
        ["gemini-3.5-flash-lite", "gemini-2.0-flash-lite"],
        contents="x", config=None, key_pool=pool, cooldown_tracker=tracker,
    )

    assert model_used == "gemini-3.5-flash-lite"
    assert call_log == ["gemini-3.5-flash-lite"]
