"""Unit coverage for the quota-safe batching/resume/checkpoint layer added
to verification_audit.py — pure functions and mocked calls, no real DB, no
real AI calls, no real sleeps. Covers items 1-11 and 15 of the quota-
stability test list (item 17); 429/503/quota-classification are covered
separately in app/ai_pipeline/test_gemini_router.py and
app/ai_pipeline/test_quota_guard.py.
"""

import uuid

import pytest

from app.ai_pipeline.quota_guard import QuotaCircuitBreaker
from scripts.verification_audit import (
    _verify_one_quota_aware,
    batch_slices,
    checkpoint_path,
    load_checkpoint,
    new_checkpoint,
    pending_ids_for_run,
    save_checkpoint,
)


# --- 1. Batch boundaries / 2. no overlap ---

def test_batch_slices_covers_every_id_exactly_once():
    ids = [str(i) for i in range(123)]
    batches = batch_slices(ids, 50)
    assert [len(b) for b in batches] == [50, 50, 23]
    flattened = [qid for batch in batches for qid in batch]
    assert flattened == ids  # exact order preserved, nothing dropped or duplicated


def test_batch_slices_no_overlap_between_batches():
    ids = [str(i) for i in range(100)]
    batches = batch_slices(ids, 30)
    seen = set()
    for batch in batches:
        batch_set = set(batch)
        assert not (batch_set & seen), "a question ID appeared in more than one batch"
        seen |= batch_set


def test_batch_slices_exact_multiple_of_batch_size():
    ids = [str(i) for i in range(100)]
    batches = batch_slices(ids, 25)
    assert len(batches) == 4
    assert all(len(b) == 25 for b in batches)


def test_batch_slices_rejects_non_positive_batch_size():
    with pytest.raises(ValueError):
        batch_slices(["a"], 0)


# --- 3. Resume after partial completion / 4. reuse of completed results ---

def test_pending_ids_excludes_already_completed():
    checkpoint = new_checkpoint(["a", "b", "c"], batch_size=50, scope={})
    checkpoint["results"]["a"] = {"question_id": "a", "audit_status": "MATCH"}
    assert pending_ids_for_run(checkpoint) == ["b", "c"]


def test_pending_ids_includes_deferred_and_permanent_failed_automatically():
    """Deferred and permanent-failed questions are NOT 'done' — a normal
    rerun retries them without needing --force-reverify-ids-file."""
    checkpoint = new_checkpoint(["a", "b", "c"], batch_size=50, scope={})
    checkpoint["results"]["a"] = {"question_id": "a"}
    checkpoint["deferred"]["b"] = {"reason": "quota"}
    checkpoint["permanent_failed"]["c"] = {"reason": "bad request"}
    assert pending_ids_for_run(checkpoint) == ["b", "c"]


def test_pending_ids_reprocesses_only_forced_ids():
    """The ONLY way to reprocess a completed question — everything else
    completed stays untouched, matching item 15 exactly."""
    checkpoint = new_checkpoint(["a", "b", "c"], batch_size=50, scope={})
    checkpoint["results"]["a"] = {"question_id": "a"}
    checkpoint["results"]["b"] = {"question_id": "b"}
    pending = pending_ids_for_run(checkpoint, force_set={"a"})
    assert pending == ["a", "c"]  # a: forced back in; b: still excluded (completed, not forced); c: never done


def test_pending_ids_empty_when_everything_done():
    checkpoint = new_checkpoint(["a", "b"], batch_size=50, scope={})
    checkpoint["results"]["a"] = {"question_id": "a"}
    checkpoint["results"]["b"] = {"question_id": "b"}
    assert pending_ids_for_run(checkpoint) == []


# --- 11. checkpoint persistence ---

def test_checkpoint_round_trips_through_disk(tmp_path):
    checkpoint = new_checkpoint(["a", "b"], batch_size=10, scope={"upload_id": None})
    checkpoint["results"]["a"] = {"question_id": "a", "audit_status": "MATCH"}

    save_checkpoint("unit-test-prefix", checkpoint, base_dir=tmp_path)
    assert checkpoint_path("unit-test-prefix", base_dir=tmp_path).exists()

    loaded = load_checkpoint("unit-test-prefix", base_dir=tmp_path)
    assert loaded["sorted_question_ids"] == ["a", "b"]
    assert loaded["results"]["a"]["audit_status"] == "MATCH"
    assert "last_updated_at" in loaded


def test_load_checkpoint_returns_none_when_absent(tmp_path):
    assert load_checkpoint("no-such-prefix", base_dir=tmp_path) is None


def test_checkpoint_resume_simulates_crash_after_partial_batch(tmp_path):
    """Simulates item 6's exact scenario: results saved for some questions,
    then the 'process' stops — a fresh load must show exactly what
    survived, never reset to empty."""
    checkpoint = new_checkpoint([str(i) for i in range(10)], batch_size=5, scope={})
    for qid in ("0", "1", "2"):
        checkpoint["results"][qid] = {"question_id": qid}
        save_checkpoint("crash-sim", checkpoint, base_dir=tmp_path)
    # "crash" here — just stop writing, nothing more happens.

    resumed = load_checkpoint("crash-sim", base_dir=tmp_path)
    assert set(resumed["results"].keys()) == {"0", "1", "2"}
    assert pending_ids_for_run(resumed) == ["3", "4", "5", "6", "7", "8", "9"]


# --- 10/13/14. worker/circuit-breaker behavior, quota-deferred never FAILED ---

class _FakePending:
    def __init__(self):
        self.id = uuid.uuid4()


def test_quota_aware_wrapper_short_circuits_when_breaker_already_tripped(monkeypatch):
    """Item 11: once tripped, subsequent questions must make ZERO calls
    into the real verification pipeline — not even an attempt."""
    import scripts.verification_audit as va

    called = {"n": 0}
    monkeypatch.setattr(va, "_verify_one", lambda *a, **k: called.__setitem__("n", called["n"] + 1))

    cb = QuotaCircuitBreaker(threshold=1)
    cb.record_quota_failure()  # trips immediately at threshold=1
    assert cb.is_tripped() is True

    result = _verify_one_quota_aware(_FakePending(), cb)

    assert result["outcome_kind"] == "deferred"
    assert called["n"] == 0  # never even attempted


def test_quota_aware_wrapper_defers_never_fails_on_quota_error(monkeypatch):
    """Item 13: a quota-classified failure must produce outcome_kind
    'deferred', never 'permanent_failed' and never an unhandled raise —
    the caller (run_batch) is what turns 'deferred' into the checkpoint's
    separate `deferred` bucket, never `results`/`permanent_failed`."""
    import scripts.verification_audit as va
    from google.genai.errors import ClientError

    def raise_quota(*a, **k):
        raise ClientError(429, {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": "x"}})

    monkeypatch.setattr(va, "_verify_one", raise_quota)

    cb = QuotaCircuitBreaker(threshold=5)
    result = _verify_one_quota_aware(_FakePending(), cb)

    assert result["outcome_kind"] == "deferred"
    assert result["outcome_kind"] != "permanent_failed"


def test_quota_aware_wrapper_permanent_error_is_failed_not_deferred(monkeypatch):
    import scripts.verification_audit as va
    from google.genai.errors import ClientError

    def raise_permanent(*a, **k):
        raise ClientError(400, {"error": {"code": 400, "status": "INVALID_ARGUMENT", "message": "x"}})

    monkeypatch.setattr(va, "_verify_one", raise_permanent)

    cb = QuotaCircuitBreaker(threshold=5)
    result = _verify_one_quota_aware(_FakePending(), cb)

    assert result["outcome_kind"] == "permanent_failed"


def test_quota_aware_wrapper_success_returns_completed(monkeypatch):
    import scripts.verification_audit as va

    monkeypatch.setattr(va, "_verify_one", lambda *a, **k: {"solver_result": "fake"})

    cb = QuotaCircuitBreaker(threshold=5)
    result = _verify_one_quota_aware(_FakePending(), cb)

    assert result["outcome_kind"] == "completed"
    assert "_duration_seconds" in result["pieces"]
