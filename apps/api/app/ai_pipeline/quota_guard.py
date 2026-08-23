"""Quota-awareness layer for the independent-verification AUDIT SCRIPT
specifically (scripts/verification_audit.py) — standalone and additive: it
wraps calls into the existing solver/verifier/verification_service code,
it does not change what any of them do or decide. Reuses
gemini_router.py's own error-classification building blocks so there is
one source of truth for "what kind of Gemini error is this", not a second,
possibly-drifting copy.

Three categories (per the quota-stability brief):
    TRANSIENT — 503/5xx, momentary — gemini_router.generate_with_fallback
        already retries these locally now (see its own fix); this module
        classifies them the same way for TELEMETRY/reporting purposes.
    QUOTA — 429 RESOURCE_EXHAUSTED — must never be retried aggressively;
        this is what trips the circuit breaker.
    PERMANENT — anything else (bad request, schema failure) — recorded,
        never retried.
"""

import logging
import threading
import time
from dataclasses import dataclass, field
from typing import Callable, Literal, TypeVar

from google.genai.errors import ClientError, ServerError

logger = logging.getLogger("conceptdna.quota_guard")

ErrorCategory = Literal["transient", "quota", "permanent"]

T = TypeVar("T")


def classify_error(exc: BaseException) -> ErrorCategory:
    """Same classification gemini_router.py's own fallback logic uses
    internally (429 RESOURCE_EXHAUSTED = quota, ServerError = transient),
    exposed here for callers that need to react differently at a HIGHER
    level than "which model to try next" — e.g. the audit script deciding
    whether to defer a whole question or trip a circuit breaker."""
    if isinstance(exc, ServerError):
        return "transient"
    if isinstance(exc, ClientError):
        code = getattr(exc, "code", None)
        status = getattr(exc, "status", None)
        if code == 429 and status == "RESOURCE_EXHAUSTED":
            return "quota"
        return "permanent"
    # Anything else (network-level, timeout, etc. that never reached a
    # structured Gemini response) is treated as transient — safest
    # assumption for something that isn't a real API-level rejection.
    return "transient"


@dataclass
class QuotaCircuitBreaker:
    """Thread-safe, process-local. Tracks consecutive QUOTA-classified
    failures across an entire batch (not per-question) — once enough
    DIFFERENT questions in a row all hit quota exhaustion, that's strong
    evidence the problem is global (the whole project/key pool is out),
    not specific to one question, so further questions should be deferred
    immediately rather than each independently re-discovering the same
    exhaustion by walking the full model/key fallback chain again.

    A single success, or a non-quota outcome, resets the streak — a lone
    429 sandwiched between successes is normal fallback behavior, not
    evidence of global exhaustion.
    """

    threshold: int = 3
    _consecutive_quota_failures: int = field(default=0, init=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, init=False)
    _tripped_at: float | None = field(default=None, init=False)

    def record_quota_failure(self) -> None:
        with self._lock:
            self._consecutive_quota_failures += 1
            if self._consecutive_quota_failures >= self.threshold and self._tripped_at is None:
                self._tripped_at = time.monotonic()
                logger.warning(
                    "Quota circuit breaker tripped after %d consecutive quota-exhaustion failures — "
                    "deferring remaining questions in this batch rather than burning further attempts.",
                    self._consecutive_quota_failures,
                )

    def record_success_or_non_quota_outcome(self) -> None:
        with self._lock:
            self._consecutive_quota_failures = 0

    def is_tripped(self) -> bool:
        with self._lock:
            return self._tripped_at is not None

    def reset(self) -> None:
        with self._lock:
            self._consecutive_quota_failures = 0
            self._tripped_at = None


class QuotaExceededError(Exception):
    """Raised by call_with_classification when the underlying call fails
    with a QUOTA-classified error — distinct from a bare re-raise so
    callers can tell "we chose not to retry this because it's quota" apart
    from "the call itself failed for some other reason"."""

    def __init__(self, original: BaseException):
        self.original = original
        super().__init__(str(original))


def call_with_classification(
    fn: Callable[[], T],
    *,
    max_transient_retries: int = 2,
    base_delay_seconds: float = 1.0,
    circuit_breaker: QuotaCircuitBreaker | None = None,
) -> T:
    """Calls `fn()` (a zero-arg callable — a solver/verifier call already
    bound to its arguments), classifying any failure:

    - TRANSIENT: retried locally with exponential backoff, up to
      `max_transient_retries` times (on top of whatever
      gemini_router.generate_with_fallback already did internally — this
      is a second, outer layer of the same policy, for the audit script's
      own call boundary, which spans a solver+verifier pair, not just one
      generate_content call).
    - QUOTA: NOT retried here at all — raises QuotaExceededError
      immediately, and records the failure on `circuit_breaker` if given.
    - PERMANENT: NOT retried — re-raised as-is immediately.

    Any successful call resets the circuit breaker's streak.
    """
    attempt = 0
    while True:
        try:
            result = fn()
            if circuit_breaker is not None:
                circuit_breaker.record_success_or_non_quota_outcome()
            return result
        except Exception as exc:
            category = classify_error(exc)
            if category == "transient" and attempt < max_transient_retries:
                attempt += 1
                backoff = base_delay_seconds * (2 ** (attempt - 1))
                logger.warning(
                    "Transient error (%s), retrying in %.1fs (attempt %d/%d)",
                    type(exc).__name__, backoff, attempt, max_transient_retries,
                )
                time.sleep(backoff)
                continue
            if category == "quota":
                if circuit_breaker is not None:
                    circuit_breaker.record_quota_failure()
                raise QuotaExceededError(exc) from exc
            if circuit_breaker is not None:
                circuit_breaker.record_success_or_non_quota_outcome()
            raise
