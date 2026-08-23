"""Unit tests for the API-key rotation + model fallback router
(app/ai_pipeline/gemini_router.py). No real network calls — genai.Client is
patched with a fake whose behavior per (api_key, model) is configured by
each test.
"""

from unittest.mock import MagicMock, patch

import pytest
from google.genai.errors import ClientError

from app.ai_pipeline import gemini_router
from app.ai_pipeline.gemini_router import GeminiKeyPool, generate_with_fallback


@pytest.fixture(autouse=True)
def _fresh_default_cooldown_tracker():
    # These tests reuse generic model/key names ("model-a", "k1", "k2", ...)
    # across many test functions and don't pass their own cooldown_tracker,
    # so they implicitly share the process-wide singleton — reset it before
    # every test so a 404/429 marked in one test can never leak into
    # another test's expectations (the cooldown feature is new; these tests
    # predate it and were written with no cooldown state in mind).
    gemini_router.get_default_cooldown_tracker().reset()
    yield
    gemini_router.get_default_cooldown_tracker().reset()


def _quota_exhausted_error() -> ClientError:
    return ClientError(
        429,
        {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": "quota exceeded"}},
    )


def _server_error() -> ClientError:
    # A non-quota error (e.g. a real 5xx/4xx) — must never trigger fallback
    # or key rotation, per "any other error still raises immediately".
    return ClientError(500, {"error": {"code": 500, "status": "INTERNAL", "message": "server error"}})


def _model_unavailable_error() -> ClientError:
    # Real, observed case (2026-08-04): a newly-created Google Cloud
    # project's key gets 404 NOT_FOUND for a model an older project's key
    # still uses fine ("gemini-2.5-flash is no longer available to new
    # users") — must trigger model fallback the same as quota exhaustion.
    return ClientError(
        404,
        {"error": {"code": 404, "status": "NOT_FOUND", "message": "model no longer available to new users"}},
    )


def _make_client_factory(behavior: dict[tuple[str, str], str]):
    """behavior maps (api_key, model) -> "success" | "quota" | "unavailable" | "error".
    Returns a function usable as the genai.Client(api_key=...) patch target."""

    def _factory(api_key: str):
        client = MagicMock()

        def _generate_content(*, model, contents=None, config=None):
            outcome = behavior.get((api_key, model))
            if outcome == "success":
                response = MagicMock()
                response.parsed = {"ok": True}
                return response
            if outcome == "quota":
                raise _quota_exhausted_error()
            if outcome == "unavailable":
                raise _model_unavailable_error()
            if outcome == "error":
                raise _server_error()
            raise AssertionError(f"Unconfigured call: key={api_key} model={model}")

        client.models.generate_content.side_effect = _generate_content
        return client

    return _factory


# --- GeminiKeyPool ---------------------------------------------------------


def test_pool_rejects_empty_key_list():
    with pytest.raises(ValueError):
        GeminiKeyPool([])


def test_pool_starts_at_first_key():
    pool = GeminiKeyPool(["k1", "k2", "k3"])
    assert pool.current_index() == 0
    assert pool.current_key() == "k1"


def test_pool_advance_moves_to_next_key():
    pool = GeminiKeyPool(["k1", "k2", "k3"])
    assert pool.advance(0) is True
    assert pool.current_index() == 1
    assert pool.current_key() == "k2"


def test_pool_advance_from_last_key_returns_false():
    pool = GeminiKeyPool(["k1", "k2"])
    pool.advance(0)
    assert pool.current_index() == 1
    assert pool.advance(1) is False
    assert pool.current_index() == 1  # unchanged


def test_pool_advance_is_race_safe_never_skips_a_key():
    """Two 'threads' both finishing key #0 at once must not jump straight
    to key #2 — only the first actually advances; the second is told
    'someone already moved us' and lands on key #1, not key #2."""
    pool = GeminiKeyPool(["k1", "k2", "k3"])
    first = pool.advance(0)
    second = pool.advance(0)  # simulates a second thread also exhausting key #0
    assert first is True
    assert second is True
    assert pool.current_index() == 1  # not 2 — key #2 was never skipped


# --- generate_with_fallback: single-key behavior (backward compatibility) --


def test_single_key_model_fallback_unchanged():
    """Requirement: existing single-key setups keep working exactly as
    before — model-level fallback within one key, no rotation involved."""
    pool = GeminiKeyPool(["only-key"])
    behavior = {
        ("only-key", "model-a"): "quota",
        ("only-key", "model-b"): "success",
    }
    with patch("app.ai_pipeline.gemini_router.genai.Client", side_effect=_make_client_factory(behavior)):
        response, model = generate_with_fallback(["model-a", "model-b"], contents="x", config="y", key_pool=pool)
    assert model == "model-b"
    assert response.parsed == {"ok": True}
    assert pool.current_index() == 0  # never rotated — only one key exists


def test_single_key_all_models_exhausted_raises():
    pool = GeminiKeyPool(["only-key"])
    behavior = {
        ("only-key", "model-a"): "quota",
        ("only-key", "model-b"): "quota",
    }
    with patch("app.ai_pipeline.gemini_router.genai.Client", side_effect=_make_client_factory(behavior)):
        with pytest.raises(ClientError) as exc_info:
            generate_with_fallback(["model-a", "model-b"], contents="x", config="y", key_pool=pool)
    assert exc_info.value.status == "RESOURCE_EXHAUSTED"


# --- generate_with_fallback: key rotation -----------------------------------


def test_first_key_exhausted_switches_to_second_key():
    pool = GeminiKeyPool(["k1", "k2"])
    behavior = {
        ("k1", "model-a"): "quota",
        ("k1", "model-b"): "quota",
        ("k2", "model-a"): "success",
        ("k2", "model-b"): "quota",
    }
    with patch("app.ai_pipeline.gemini_router.genai.Client", side_effect=_make_client_factory(behavior)):
        response, model = generate_with_fallback(["model-a", "model-b"], contents="x", config="y", key_pool=pool)
    assert model == "model-a"
    assert pool.current_index() == 1  # rotated to key #2


def test_second_key_exhausted_switches_to_third_key():
    pool = GeminiKeyPool(["k1", "k2", "k3"])
    behavior = {
        ("k1", "model-a"): "quota",
        ("k2", "model-a"): "quota",
        ("k3", "model-a"): "success",
    }
    with patch("app.ai_pipeline.gemini_router.genai.Client", side_effect=_make_client_factory(behavior)):
        response, model = generate_with_fallback(["model-a"], contents="x", config="y", key_pool=pool)
    assert model == "model-a"
    assert pool.current_index() == 2  # rotated twice, landed on key #3


def test_model_unavailable_404_falls_back_to_next_model():
    """Real, observed case: a model returns 404 NOT_FOUND for the current
    key/project (not a quota issue) — must fall back to the next model in
    the chain, same as a 429 would, without switching keys."""
    pool = GeminiKeyPool(["k1"])
    behavior = {
        ("k1", "model-a"): "unavailable",
        ("k1", "model-b"): "success",
    }
    with patch("app.ai_pipeline.gemini_router.genai.Client", side_effect=_make_client_factory(behavior)):
        response, model = generate_with_fallback(["model-a", "model-b"], contents="x", config="y", key_pool=pool)
    assert model == "model-b"
    assert pool.current_index() == 0  # no key rotation needed


def test_all_models_unavailable_for_key_switches_to_next_key():
    """A key where every configured model 404s (e.g. a brand-new project
    lacking access to models an older project's key has) is treated the
    same as full quota exhaustion — rotate to the next key."""
    pool = GeminiKeyPool(["k1", "k2"])
    behavior = {
        ("k1", "model-a"): "unavailable",
        ("k1", "model-b"): "unavailable",
        ("k2", "model-a"): "success",
    }
    with patch("app.ai_pipeline.gemini_router.genai.Client", side_effect=_make_client_factory(behavior)):
        response, model = generate_with_fallback(["model-a", "model-b"], contents="x", config="y", key_pool=pool)
    assert model == "model-a"
    assert pool.current_index() == 1


def test_transient_single_model_failure_retries_same_key_via_model_fallback():
    """A 429 on one model within a key falls back to the NEXT MODEL, not
    the next key — mirrors the existing "RPM-style" transient failure,
    which the existing model-fallback chain already absorbs without any
    key switch."""
    pool = GeminiKeyPool(["k1", "k2"])
    behavior = {
        ("k1", "model-a"): "quota",  # e.g. a transient per-minute limit
        ("k1", "model-b"): "success",
    }
    with patch("app.ai_pipeline.gemini_router.genai.Client", side_effect=_make_client_factory(behavior)):
        response, model = generate_with_fallback(["model-a", "model-b"], contents="x", config="y", key_pool=pool)
    assert model == "model-b"
    assert pool.current_index() == 0  # still on the first key — no rotation needed


def test_all_keys_and_models_exhausted_raises_final_error():
    """Once every (key, model) combination is exhausted, the call raises —
    this is what the job-level pause behavior is built on (workers/tasks.py
    catches the exception and marks the job failed, unchanged)."""
    pool = GeminiKeyPool(["k1", "k2"])
    behavior = {
        ("k1", "model-a"): "quota",
        ("k2", "model-a"): "quota",
    }
    with patch("app.ai_pipeline.gemini_router.genai.Client", side_effect=_make_client_factory(behavior)):
        with pytest.raises(ClientError) as exc_info:
            generate_with_fallback(["model-a"], contents="x", config="y", key_pool=pool)
    assert exc_info.value.status == "RESOURCE_EXHAUSTED"
    assert pool.current_index() == 1  # stayed on the last key, did not wrap around


def test_non_quota_error_raises_immediately_no_fallback_no_rotation():
    """A genuine (non-quota) error must never trigger model fallback or key
    rotation — only 429 RESOURCE_EXHAUSTED does. Silently papering over a
    real failure is explicitly disallowed."""
    pool = GeminiKeyPool(["k1", "k2"])
    behavior = {
        ("k1", "model-a"): "error",
        ("k1", "model-b"): "success",  # must never be reached
        ("k2", "model-a"): "success",  # must never be reached
    }
    with patch("app.ai_pipeline.gemini_router.genai.Client", side_effect=_make_client_factory(behavior)):
        with pytest.raises(ClientError) as exc_info:
            generate_with_fallback(["model-a", "model-b"], contents="x", config="y", key_pool=pool)
    assert exc_info.value.code == 500
    assert pool.current_index() == 0  # untouched


def test_empty_model_list_rejected():
    pool = GeminiKeyPool(["k1"])
    with pytest.raises(ValueError):
        generate_with_fallback([], contents="x", config="y", key_pool=pool)
