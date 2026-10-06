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
caller's model list has failed for that key — any other error (a
non-quota/non-availability/non-transient 4xx, e.g. a real bad-request) still
raises immediately. This is a quota/availability/transient-outage
workaround, not a general-purpose retry; per-item retry-from-scratch (e.g.
run_concurrent's max_retries) still covers whatever's left over, and a
retry-from-scratch call naturally reuses whichever key is currently active
rather than skipping ahead, since it starts a fresh
generate_with_fallback() call against the pool's current state.

Three conditions trigger model fallback (see _should_fall_back_to_next_model):
429 RESOURCE_EXHAUSTED (quota), 404 NOT_FOUND (the model exists but isn't
reachable via the current API key/project — a real, observed case: a
newly-created Google Cloud project can lack access to a model an older
project's key still uses fine, e.g. "gemini-2.5-flash is no longer
available to new users"), and a transient 5xx ServerError (e.g. 503
UNAVAILABLE — a momentary overload, not a quota/availability problem).
The first two mean "this (key, model) pair won't serve the request right
now, try the next one" and fall back immediately; the third gets a short
bounded local backoff-retry on the SAME model first (TRANSIENT_MAX_RETRIES,
TRANSIENT_BACKOFF_BASE_SECONDS below), since a brief overload often clears
before a fallback hop would even be needed — real bug fixed here
(Memory.md): ServerError is a SIBLING of ClientError (both extend APIError
directly, not one inheriting from the other), so it was previously not
caught by this function's `except ClientError` at all — a transient 503
used to kill the entire call on the very first model, with zero fallback
and zero retry. This only WIDENS retry/fallback coverage; it changes
nothing for any call that already succeeded or that already failed for a
genuinely non-retryable reason.

Cross-call cooldown (Memory.md, added after a real 100-question audit run
measured 1,326 AI HTTP attempts for ~165 successful calls — most of the
excess was every single call independently re-discovering the same
handful of dead/exhausted models from scratch, since nothing previously
remembered a 429/404 result across calls). See ModelCooldownTracker
below: once a (key, model) pair fails with quota exhaustion or
key-unavailability, it's skipped (no HTTP attempt) on subsequent calls
for a configurable cooldown window, then eligible again. This changes
only WHICH (key, model) pairs get attempted and in what order within a
single generate_with_fallback call when some are cooling down — it never
removes a model from the configured chain, never changes which errors
trigger fallback, and if EVERY model for the current key is cooling down,
cooldown is ignored entirely for that pass so the function always
attempts something rather than manufacturing a failure.
"""

import logging
import threading
import time
import uuid
from collections.abc import Callable
from typing import Any

from google import genai
from google.genai.errors import ClientError, ServerError

from app.ai_pipeline.gemini_pricing import estimate_cost_usd
from app.core.config import get_settings

logger = logging.getLogger("conceptdna.gemini_router")

# ServerError (5xx — 503 UNAVAILABLE, 500, 504) is a SIBLING of ClientError
# (both extend APIError directly, confirmed via the SDK's class hierarchy —
# ServerError is NOT a ClientError subclass), so it was previously not
# caught by this function's `except ClientError` at all: a transient 503
# used to kill the entire call on the very first model tried, with zero
# fallback and zero retry — a real bug found via live 503s during the
# verification-architecture work (Memory.md). Fixed here by catching both;
# this only WIDENS what gets retried/falls back — it never changes
# behavior for anything that already worked, so it's safe for every
# existing caller (extraction/classification/answer-key/validation), not
# just the newer solver/verifier stages.
def _is_transient_server_error(exc: Exception) -> bool:
    return isinstance(exc, ServerError)


def _is_quota_exhausted(exc: Exception) -> bool:
    return getattr(exc, "code", None) == 429 and getattr(exc, "status", None) == "RESOURCE_EXHAUSTED"


def _is_model_unavailable_for_key(exc: Exception) -> bool:
    """404 NOT_FOUND from Gemini means this specific model isn't reachable
    with the current API key/project — real, observed case (2026-08-04): a
    newly-created Google Cloud project got 'This model .../gemini-2.5-flash
    is no longer available to new users' for a model that IS still fully
    usable via an older project's key. This is the exact same 'this
    (key, model) pair doesn't work right now, try the next model' situation
    as quota exhaustion, not a real failure to surface — an older key in the
    same rotation pool may have full access to the same model."""
    return getattr(exc, "code", None) == 404 and getattr(exc, "status", None) == "NOT_FOUND"


def _should_fall_back_to_next_model(exc: Exception) -> bool:
    return _is_quota_exhausted(exc) or _is_model_unavailable_for_key(exc) or _is_transient_server_error(exc)


# Bounded local retry for a transient 5xx on the SAME model before falling
# through to the next one — a momentary overload often clears in seconds,
# so retrying once or twice in place is cheaper than burning a fallback
# hop. Quota/404 skip this entirely and fall back immediately (retrying a
# genuinely exhausted quota in place would just waste the attempt).
TRANSIENT_MAX_RETRIES = 2
TRANSIENT_BACKOFF_BASE_SECONDS = 1.0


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

    def key_at(self, index: int) -> str:
        """Read-only access by position, for model-first routing (which walks
        every key without moving the shared current-key pointer)."""
        return self._keys[index]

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


class ModelCooldownTracker:
    """Process-wide, thread-safe cache of (api_key, model) pairs currently
    cooling down after a 404 (unavailable-for-key) or 429 (quota-exhausted)
    response — a pure efficiency layer over generate_with_fallback's
    existing per-call fallback. A cooling-down pair is skipped WITHOUT an
    HTTP attempt on subsequent calls; nothing about which errors trigger
    fallback, the transient-ServerError retry, or the configured model
    order changes because of this (see _should_fall_back_to_next_model,
    TRANSIENT_MAX_RETRIES — both untouched).

    Keyed by the literal API key string (never logged from here — callers
    only ever log key_index), not by pool position, so cooldown state can't
    be misattributed across two different GeminiKeyPool instances that
    happen to both call their first key "index 0" (e.g. in tests)."""

    def __init__(self):
        self._cooldown_until: dict[tuple[str, str], float] = {}
        self._lock = threading.Lock()

    def mark_cooldown(self, api_key: str, model: str, seconds: float) -> None:
        with self._lock:
            self._cooldown_until[(api_key, model)] = time.monotonic() + seconds

    def is_cooling_down(self, api_key: str, model: str) -> bool:
        with self._lock:
            until = self._cooldown_until.get((api_key, model))
            return until is not None and time.monotonic() < until

    def reset(self) -> None:
        """Test-only: clear all cooldown state."""
        with self._lock:
            self._cooldown_until.clear()


_default_cooldown_tracker = ModelCooldownTracker()


def get_default_cooldown_tracker() -> ModelCooldownTracker:
    """Process-wide singleton, mirroring get_default_key_pool()'s lifetime:
    persists across tasks within a worker process, resets naturally on
    worker restart."""
    return _default_cooldown_tracker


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
    cooldown_tracker: "ModelCooldownTracker | None" = None,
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

    Raises the final ClientError/ServerError once every key/model combination is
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
    cooldowns = cooldown_tracker or get_default_cooldown_tracker()
    settings = get_settings()
    last_exc: Exception | None = None

    while True:
        key_index = pool.current_index()
        api_key = pool.current_key()

        # Safety valve (item 4 of the cooldown brief): if every model is
        # currently cooling down for this key, ignore cooldown entirely for
        # this pass rather than skip all of them and manufacture a
        # failure — always attempt something. A second, ignore_cooldown
        # pass exists only for the extremely narrow race where SOME models
        # were cooling down when this pass started but ALL become cooling
        # down mid-pass (a concurrent thread's failure lands in between) —
        # models is non-empty, so that second pass is guaranteed to
        # attempt at least one real call.
        for ignore_cooldown in (False, True):
            apply_cooldown_filter = not ignore_cooldown and not all(
                cooldowns.is_cooling_down(api_key, m) for m in models
            )
            attempted_any = False

            for i, model in enumerate(models):
                if apply_cooldown_filter and cooldowns.is_cooling_down(api_key, model):
                    logger.debug("key=#%d model=%s skipped (cooling down)", key_index, model)
                    continue
                attempted_any = True

                # Bound to a local variable, not chained (`genai.Client(...).models...`):
                # Client.models appears to hold only a weak back-reference to
                # its parent, so chaining lets the temporary Client get
                # garbage-collected — closing its underlying httpx client via
                # __del__ — before the call below runs. Verified empirically
                # elsewhere in this pipeline; binding first does not.
                client = genai.Client(api_key=api_key)
                transient_attempt = 0
                while True:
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
                    except (ClientError, ServerError) as exc:
                        elapsed_ms = int((time.monotonic() - started) * 1000)
                        _record_usage_event(
                            stage=stage, upload_id=upload_id, key_index=key_index, model=model, contents=contents,
                            response_time_ms=elapsed_ms, success=False, error_type=type(exc).__name__,
                        )
                        last_exc = exc

                        if _is_transient_server_error(exc) and transient_attempt < TRANSIENT_MAX_RETRIES:
                            transient_attempt += 1
                            backoff = TRANSIENT_BACKOFF_BASE_SECONDS * (2 ** (transient_attempt - 1))
                            logger.warning(
                                "key=#%d model=%s transient server error (%s), retrying same model in %.1fs "
                                "(attempt %d/%d)", key_index, model, type(exc).__name__, backoff,
                                transient_attempt, TRANSIENT_MAX_RETRIES,
                            )
                            time.sleep(backoff)
                            continue  # retry the SAME model, not the next one yet

                        if _should_fall_back_to_next_model(exc):
                            if _is_quota_exhausted(exc):
                                reason = "quota exhausted"
                                cooldowns.mark_cooldown(api_key, model, settings.gemini_model_cooldown_quota_seconds)
                            elif _is_model_unavailable_for_key(exc):
                                reason = "model unavailable for this key"
                                cooldowns.mark_cooldown(
                                    api_key, model, settings.gemini_model_cooldown_unavailable_seconds
                                )
                            else:
                                reason = "transient server error persisted past local retries"
                            if i + 1 < len(models):
                                logger.warning(
                                    "key=#%d model=%s %s, falling back to %s", key_index, model, reason, models[i + 1]
                                )
                            else:
                                logger.warning("key=#%d model=%s %s (last model for this key)", key_index, model, reason)
                            break  # out of the transient-retry while, on to the next model
                        raise
                # end transient-retry while — fall through to next model in the for loop

            if attempted_any:
                break  # got at least one real attempt in this pass — no need for the ignore_cooldown pass

        # Every model actually attempted for this key returned 429/transient.
        if not pool.advance(key_index):
            raise last_exc
        logger.warning(
            "All %d model(s) exhausted for API key #%d — switching to key #%d",
            len(models), key_index, pool.current_index(),
        )


class NoAcceptableResponseError(RuntimeError):
    """Every attempt either failed with a fall-back-able error or returned a
    response the caller's `accept` check rejected (e.g. a page read that came
    back with zero questions)."""


def generate_model_first(
    models: list[str],
    contents: Any,
    config: Any,
    *,
    accept: "Callable[[Any], bool] | None" = None,
    max_attempts: int = 8,
    max_keys_per_model: int | None = None,
    key_pool: GeminiKeyPool | None = None,
    cooldown_tracker: "ModelCooldownTracker | None" = None,
    stage: str | None = None,
    upload_id: "uuid.UUID | None" = None,
) -> tuple[Any, str]:
    """Model-major routing for calls where answer QUALITY matters more than
    saving quota (ingestion-time vision recovery): the strongest model is
    tried on every key before dropping to the next model, instead of
    generate_with_fallback's key-major order, which on a momentary 503 for
    the strong model falls straight to a weak model on the SAME key.
    Measured live (2026-10-06): 503s on gemini-3.6/3.7/3.8-flash land on a
    random key each time, never consistently on one, so the next key
    usually serves the same model fine.

    Also treats a successful-but-unusable response as a failure when
    `accept` is given (real case: flash-lite returning a valid page read
    with zero questions for a page that clearly has questions — previously
    counted as success, so nothing else was ever tried).

    A transient 5xx moves straight to the next key (no in-place sleep/retry:
    another key is the faster retry). Quota/404 mark the (key, model) pair
    cooling down, same as generate_with_fallback. Stateless with respect
    to the pool's shared "current key" pointer — it starts from the current
    key and wraps around, but never advances the pointer, so it can't
    disturb other callers' key-major rotation. At most `max_attempts`
    HTTP calls are made, bounding the cost of a genuinely unreadable input.

    `max_keys_per_model` caps the calls spent on one model before moving
    to the next. Measured on a live fixture run (2026-10-06): when a model
    is overloaded it 503s on EVERY key at that moment, so without this cap
    7 keys x 1 model used up the whole attempt budget and the next strong
    model was tried once at most (2 of 7 pages lost that way).
    """
    if not models:
        raise ValueError("models must be a non-empty list.")
    pool = key_pool or get_default_key_pool()
    cooldowns = cooldown_tracker or get_default_cooldown_tracker()
    settings = get_settings()
    start = pool.current_index()
    key_order = [(start + i) % pool.key_count() for i in range(pool.key_count())]

    attempts = 0
    last_problem = "no attempt made"
    for model in models:
        model_attempts = 0
        for key_index in key_order:
            if max_keys_per_model is not None and model_attempts >= max_keys_per_model:
                break
            if attempts >= max_attempts:
                raise NoAcceptableResponseError(f"no acceptable response after {attempts} attempts ({last_problem})")
            api_key = pool.key_at(key_index)
            if cooldowns.is_cooling_down(api_key, model):
                continue
            attempts += 1
            model_attempts += 1
            client = genai.Client(api_key=api_key)  # bound first — see generate_with_fallback
            started = time.monotonic()
            try:
                response = client.models.generate_content(model=model, contents=contents, config=config)
            except (ClientError, ServerError) as exc:
                _record_usage_event(
                    stage=stage, upload_id=upload_id, key_index=key_index, model=model, contents=contents,
                    response_time_ms=int((time.monotonic() - started) * 1000), success=False,
                    error_type=type(exc).__name__,
                )
                if not _should_fall_back_to_next_model(exc):
                    raise
                if _is_quota_exhausted(exc):
                    cooldowns.mark_cooldown(api_key, model, settings.gemini_model_cooldown_quota_seconds)
                elif _is_model_unavailable_for_key(exc):
                    cooldowns.mark_cooldown(api_key, model, settings.gemini_model_cooldown_unavailable_seconds)
                last_problem = f"key #{key_index} {model}: {type(exc).__name__} {getattr(exc, 'code', '')}"
                logger.warning("model-first: %s — trying next", last_problem)
                continue
            elapsed_ms = int((time.monotonic() - started) * 1000)
            if accept is not None and not accept(response):
                _record_usage_event(
                    stage=stage, upload_id=upload_id, key_index=key_index, model=model, contents=contents,
                    response_time_ms=elapsed_ms, success=False, usage_metadata=response.usage_metadata,
                    error_type="UnacceptableResponse",
                )
                last_problem = f"key #{key_index} {model}: response rejected by accept check"
                logger.warning("model-first: %s — trying next", last_problem)
                continue
            _record_usage_event(
                stage=stage, upload_id=upload_id, key_index=key_index, model=model, contents=contents,
                response_time_ms=elapsed_ms, success=True, usage_metadata=response.usage_metadata,
            )
            return response, model
    raise NoAcceptableResponseError(f"no acceptable response after {attempts} attempts ({last_problem})")
