"""Shared Gemini call layer: model fallback chain + API-key rotation.

Every AI pipeline stage (extraction, classification, answer-key, validation)
needs the identical "walk an ordered model list, advance only on a 429
RESOURCE_EXHAUSTED" behavior — previously duplicated four times on purpose,
to keep each stage's fallback chain independently tunable (see each stage
module's own docstring history). Adding API-key rotation on top of four
separate copies would have meant duplicating the rotation logic four times
too, so it's centralized here instead — a net simplification (four
near-identical loops collapse into one), not a rewrite: each stage's
prompts/schemas/persistence are completely untouched. Only the "which (key,
model) do I call next" mechanics moved into one shared place, exactly the
"AI router" role asked for.

Key-rotation semantics: a key is only abandoned after EVERY model in the
caller's model list has failed for that key — any other error (network,
5xx, a non-quota/non-availability 4xx) still raises immediately, exactly
like the existing model-fallback behavior. This is a quota/availability
workaround, not a general-purpose retry; per-item retry-from-scratch (e.g.
run_concurrent's max_retries) already covers transient failures, and a
retry-from-scratch call naturally reuses whichever key is currently active
rather than skipping ahead, since it starts a fresh
generate_with_fallback() call against the pool's current state.

Two conditions trigger model fallback (see _should_fall_back_to_next_model):
429 RESOURCE_EXHAUSTED (quota), and 404 NOT_FOUND (the model exists but
isn't reachable via the current API key/project — a real, observed case:
a newly-created Google Cloud project can lack access to a model an older
project's key still uses fine, e.g. "gemini-2.5-flash is no longer
available to new users"). Both mean the same practical thing: this
(key, model) pair won't serve the request right now, try the next one.
"""

import logging
import threading
import time
import uuid
from typing import Any

from google import genai
from google.genai.errors import ClientError

from app.ai_pipeline.gemini_pricing import estimate_cost_usd
from app.core.config import get_settings

logger = logging.getLogger("conceptdna.gemini_router")


def _is_quota_exhausted(exc: ClientError) -> bool:
    return exc.code == 429 and exc.status == "RESOURCE_EXHAUSTED"


def _is_model_unavailable_for_key(exc: ClientError) -> bool:
    """404 NOT_FOUND from Gemini means this specific model isn't reachable
    with the current API key/project — real, observed case (2026-08-04): a
    newly-created Google Cloud project got 'This model .../gemini-2.5-flash
    is no longer available to new users' for a model that IS still fully
    usable via an older project's key. This is the exact same 'this
    (key, model) pair doesn't work right now, try the next model' situation
    as quota exhaustion, not a real failure to surface — an older key in the
    same rotation pool may have full access to the same model."""
    return exc.code == 404 and exc.status == "NOT_FOUND"


def _should_fall_back_to_next_model(exc: ClientError) -> bool:
    return _is_quota_exhausted(exc) or _is_model_unavailable_for_key(exc)


def _count_images(contents: Any) -> int:
    """Best-effort count of image parts in a contents list, for the
    images_sent usage-tracking column. contents is whatever shape a caller
    built for generate_content — a list possibly containing types.Part
    objects with an image mime_type, plus plain strings for text."""
    if not isinstance(contents, list):
        return 0
    count = 0
    for item in contents:
        inline_data = getattr(item, "inline_data", None)
        mime_type = getattr(inline_data, "mime_type", None) if inline_data else None
        if mime_type and mime_type.startswith("image/"):
            count += 1
    return count


def _record_usage_event(
    *,
    stage: str | None,
    upload_id: "uuid.UUID | None",
    key_index: int,
    model: str,
    contents: Any,
    response_time_ms: int,
    success: bool,
    usage_metadata: Any = None,
    error_type: str | None = None,
) -> None:
    """Persists one real API call/attempt. Opens and closes its own short
    session rather than requiring every caller up the stack (extractor.py,
    classifier.py, validator.py, answer_key.py, and everything that calls
    them) to thread a SQLAlchemy session through just for logging — a small
    extra commit per call is an acceptable, well-precedented cost in this
    pipeline (it already commits per-page/per-question for progress
    tracking throughout). Never raises: a usage-tracking failure must not
    take down a real pipeline call.
    """
    if stage is None:
        return  # instrumentation is opt-in per caller (see generate_with_fallback)
    try:
        # Imported here, not at module top, to avoid gemini_router.py (a
        # low-level provider utility with no other DB dependency) pulling in
        # the whole ORM/session stack for every caller that doesn't care
        # about usage tracking.
        from app.core.db import SessionLocal
        from app.ai_pipeline.usage_models import AiUsageEvent

        input_tokens = None
        output_tokens = None
        cost = None
        if usage_metadata is not None:
            input_tokens = usage_metadata.prompt_token_count
            output_tokens = (usage_metadata.candidates_token_count or 0) + (
                usage_metadata.thoughts_token_count or 0
            )
            if input_tokens is not None and output_tokens is not None:
                cost = estimate_cost_usd(model, input_tokens, output_tokens)

        db = SessionLocal()
        try:
            db.add(
                AiUsageEvent(
                    stage=stage,
                    upload_id=upload_id,
                    key_index=key_index,
                    model=model,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    images_sent=_count_images(contents),
                    response_time_ms=response_time_ms,
                    estimated_cost_usd=cost,
                    success=success,
                    error_type=error_type,
                )
            )
            db.commit()
        finally:
            db.close()
    except Exception:
        logger.exception("Failed to record AI usage event (stage=%s, model=%s) — continuing anyway", stage, model)


class GeminiKeyPool:
    """Ordered pool of API keys with a shared, thread-safe "current key"
    pointer. Forward-only within a process's lifetime — once a key is
    abandoned it isn't retried until the pool itself is rebuilt (a fresh
    worker process), matching how model exhaustion already behaves
    (Gemini's daily quota doesn't recover mid-process either)."""

    def __init__(self, api_keys: list[str]):
        if not api_keys:
            raise ValueError("GeminiKeyPool needs at least one API key.")
        self._keys = list(api_keys)
        self._index = 0
        self._lock = threading.Lock()

    def current_key(self) -> str:
        with self._lock:
            return self._keys[self._index]

    def current_index(self) -> int:
        with self._lock:
            return self._index

    def key_count(self) -> int:
        return len(self._keys)

    def advance(self, from_index: int) -> bool:
        """Moves past `from_index` to the next key, but only if the pool is
        still sitting at from_index — i.e. nobody else already advanced past
        it. Makes concurrent exhaustion from multiple worker threads safe:
        if two threads both finish exhausting key #0 at the same moment,
        only the first actually advances the pointer (0 -> 1); the second
        sees the index has already moved and returns True without skipping
        straight to key #2, so the caller just retries against the
        (already-advanced) current key instead. Returns False only when
        from_index is genuinely still the last key."""
        with self._lock:
            if self._index != from_index:
                return True
            if self._index + 1 < len(self._keys):
                self._index += 1
                return True
            return False


_default_pool: GeminiKeyPool | None = None
_default_pool_lock = threading.Lock()


def get_default_key_pool() -> GeminiKeyPool:
    """Process-wide singleton, lazily built from settings. A long-lived
    Celery worker process (--pool=solo) handles many tasks over its
    lifetime — the pool's rotation state deliberately persists across tasks
    within that process (an exhausted key stays skipped for later
    questions/jobs too, not just the rest of the call it was exhausted on),
    and resets naturally on worker restart, matching how the daily quota
    itself actually recovers."""
    global _default_pool
    if _default_pool is None:
        with _default_pool_lock:
            if _default_pool is None:
                settings = get_settings()
                keys = settings.effective_gemini_api_keys()
                if not keys:
                    raise RuntimeError("Missing required settings: gemini_api_key (or gemini_api_keys)")
                _default_pool = GeminiKeyPool(keys)
    return _default_pool


def generate_with_fallback(
    models: list[str],
    contents: Any,
    config: Any,
    *,
    key_pool: GeminiKeyPool | None = None,
    stage: str | None = None,
    upload_id: "uuid.UUID | None" = None,
) -> tuple[Any, str]:
    """Tries every (key, model) pair in nested order: all models for the
    current key, then advance to the next key and try all models again, and
    so on. Returns (response, model_used) from whichever call first
    succeeds — model_used is the model name only (the existing contract
    every caller already persists); which key served the request is a
    routing detail, surfaced only via logging (key index, never the key
    value itself), per instruction.

    stage/upload_id are optional usage-tracking context (see
    app/ai_pipeline/usage_models.py) — every attempt, success or failure, is
    recorded when stage is given; omit it (the default) to call this
    without any usage tracking at all, e.g. from a test or a one-off script.

    Raises the final ClientError once every key/model combination is
    exhausted (or immediately, for any non-quota error) — this matches what
    each stage's own loop already did before centralizing here: the old
    per-stage "raise RuntimeError('All Gemini models exhausted...')" after
    the loop was unreachable dead code, since the loop's own last-model
    branch already re-raised the real ClientError directly. Letting the
    real error surface is strictly more useful for diagnosis (the quota
    error carries which model/quota-dimension was hit) than a generic
    string ever was.
    """
    if not models:
        raise ValueError("models must be a non-empty list.")

    pool = key_pool or get_default_key_pool()
    last_exc: ClientError | None = None

    while True:
        key_index = pool.current_index()
        api_key = pool.current_key()
        for i, model in enumerate(models):
            # Bound to a local variable, not chained (`genai.Client(...).models...`):
            # Client.models appears to hold only a weak back-reference to
            # its parent, so chaining lets the temporary Client get
            # garbage-collected — closing its underlying httpx client via
            # __del__ — before the call below runs. Verified empirically
            # elsewhere in this pipeline; binding first does not.
            client = genai.Client(api_key=api_key)
            started = time.monotonic()
            try:
                response = client.models.generate_content(model=model, contents=contents, config=config)
                elapsed_ms = int((time.monotonic() - started) * 1000)
                logger.debug("key=#%d model=%s succeeded", key_index, model)
                _record_usage_event(
                    stage=stage, upload_id=upload_id, key_index=key_index, model=model, contents=contents,
                    response_time_ms=elapsed_ms, success=True, usage_metadata=response.usage_metadata,
                )
                return response, model
            except ClientError as exc:
                elapsed_ms = int((time.monotonic() - started) * 1000)
                _record_usage_event(
                    stage=stage, upload_id=upload_id, key_index=key_index, model=model, contents=contents,
                    response_time_ms=elapsed_ms, success=False, error_type=type(exc).__name__,
                )
                last_exc = exc
                if _should_fall_back_to_next_model(exc):
                    reason = "quota exhausted" if _is_quota_exhausted(exc) else "model unavailable for this key"
                    if i + 1 < len(models):
                        logger.warning(
                            "key=#%d model=%s %s, falling back to %s", key_index, model, reason, models[i + 1]
                        )
                    else:
                        logger.warning("key=#%d model=%s %s (last model for this key)", key_index, model, reason)
                    continue
                raise

        # Every model in the chain returned 429 for this key.
        if not pool.advance(key_index):
            raise last_exc
        logger.warning(
            "All %d model(s) exhausted for API key #%d — switching to key #%d",
            len(models), key_index, pool.current_index(),
        )
