"""Unit coverage for the verification decision table
(decide_verification_outcome) — pure function, no DB/AI, so every branch is
tested directly. This is the exact logic that fixes the real Kc bug: a
confident, internally-consistent independent result that DISAGREES with
the stored answer must become needs_review, never silently verified.

Also covers _verify_one's verifier-only retry (added after the first
sample audit found a transient verifier failure wastefully triggering a
full solver recompute) — solve_question and verify_solution are
monkeypatched at their point of use inside verification_service, and call
counts prove the fix.
"""

import uuid

import pytest

from app.ai_pipeline.deterministic_verifier import DeterministicCheckResult
from app.ai_pipeline.schemas import SolverResult, VerifierResult
from app.ai_pipeline import verification_service
from app.ai_pipeline.verification_service import (
    _PendingVerification,
    _verify_one,
    decide_verification_outcome,
    select_unverified,
)


def _solver(status="SOLVED", selected=3, confidence=0.95, ambiguity_notes=""):
    return SolverResult(
        derived_answer="9M^2/28", selected_option_order_index=selected, reasoning="derivation...",
        confidence=confidence, status=status, ambiguity_notes=ambiguity_notes,
    )


def _verifier(verdict="VERIFIED", reasoning_valid=True, answer_valid=True, selected_option_valid=True, confidence=0.95, reason="checked"):
    return VerifierResult(
        verdict=verdict, reasoning_valid=reasoning_valid, answer_valid=answer_valid,
        selected_option_valid=selected_option_valid, confidence=confidence, reason=reason,
        derived_answer="9M^2/28",
    )


def test_solver_needs_review_short_circuits_to_needs_review():
    outcome = decide_verification_outcome(
        solver_result=_solver(status="NEEDS_REVIEW", ambiguity_notes="genuinely ambiguous"),
        deterministic_result=None, verifier_result=None, verifier_skipped=False,
        existing_correct_option_order_index=2,
    )
    assert outcome.status == "needs_review"
    assert outcome.canonical_option_order_index is None
    assert "ambiguous" in outcome.reason


def test_solver_none_is_needs_review():
    outcome = decide_verification_outcome(
        solver_result=None, deterministic_result=None, verifier_result=None,
        verifier_skipped=False, existing_correct_option_order_index=2,
    )
    assert outcome.status == "needs_review"


def test_verifier_failed_verdict_wins():
    outcome = decide_verification_outcome(
        solver_result=_solver(), deterministic_result=None,
        verifier_result=_verifier(verdict="FAILED", reason="question is malformed"),
        verifier_skipped=False, existing_correct_option_order_index=2,
    )
    assert outcome.status == "failed"
    assert outcome.canonical_option_order_index is None


def test_verifier_needs_review_verdict_wins():
    outcome = decide_verification_outcome(
        solver_result=_solver(), deterministic_result=None,
        verifier_result=_verifier(verdict="NEEDS_REVIEW", reason="genuinely ambiguous"),
        verifier_skipped=False, existing_correct_option_order_index=2,
    )
    assert outcome.status == "needs_review"


def test_the_exact_kc_bug_case_verified_but_disagrees_with_stored_answer():
    """The real bug: solver+verifier confidently and consistently pick
    option index 3 (9M^2/28), but the stored answer is option index 2
    (M^2/7). This MUST be needs_review, never verified, and the old
    answer must never be silently overwritten (checked separately in the
    apply-side integration, this test only covers the decision)."""
    outcome = decide_verification_outcome(
        solver_result=_solver(selected=3, confidence=0.96),
        deterministic_result=DeterministicCheckResult(checked=True, method="sympy_symbolic_equality", matched_option_order_index=3),
        verifier_result=_verifier(verdict="VERIFIED"),
        verifier_skipped=False,
        existing_correct_option_order_index=2,
    )
    assert outcome.status == "needs_review"
    assert outcome.canonical_option_order_index == 3
    assert "differs from the stored answer" in outcome.reason


def test_agreement_with_stored_answer_is_verified():
    outcome = decide_verification_outcome(
        solver_result=_solver(selected=2, confidence=0.96),
        deterministic_result=DeterministicCheckResult(checked=True, method="sympy_symbolic_equality", matched_option_order_index=2),
        verifier_result=_verifier(verdict="VERIFIED"),
        verifier_skipped=False,
        existing_correct_option_order_index=2,
    )
    assert outcome.status == "verified"
    assert outcome.canonical_option_order_index == 2


def test_deterministic_proof_skip_path_agreement_is_verified_without_verifier():
    """The cost-optimization path: verifier was skipped (verifier_result is
    None), but deterministic proof + solver confidence already settled it,
    and it agrees with the stored answer."""
    outcome = decide_verification_outcome(
        solver_result=_solver(selected=2, confidence=0.96),
        deterministic_result=DeterministicCheckResult(checked=True, method="sympy_symbolic_equality", matched_option_order_index=2),
        verifier_result=None, verifier_skipped=True,
        existing_correct_option_order_index=2,
    )
    assert outcome.status == "verified"
    assert outcome.canonical_option_order_index == 2


def test_deterministic_proof_skip_path_disagreement_is_needs_review_never_verified():
    """Same skip path, but the mathematically-proven canonical answer
    disagrees with the stored one — must still be needs_review, the
    skip-path is not exempt from the "never silently overwrite" rule."""
    outcome = decide_verification_outcome(
        solver_result=_solver(selected=3, confidence=0.96),
        deterministic_result=DeterministicCheckResult(checked=True, method="sympy_symbolic_equality", matched_option_order_index=3),
        verifier_result=None, verifier_skipped=True,
        existing_correct_option_order_index=2,
    )
    assert outcome.status == "needs_review"
    assert outcome.canonical_option_order_index == 3


def test_verified_verdict_with_inconsistent_subfield_downgrades_to_needs_review():
    """Don't rubber-stamp the verdict word: VERIFIED with a False sub-field
    is treated as needs_review, not trusted blindly."""
    outcome = decide_verification_outcome(
        solver_result=_solver(),
        deterministic_result=None,
        verifier_result=_verifier(verdict="VERIFIED", selected_option_valid=False),
        verifier_skipped=False,
        existing_correct_option_order_index=3,
    )
    assert outcome.status == "needs_review"


def test_no_prior_solver_result_default_none_behaves_exactly_as_before():
    """Regression guard: the new prior_solver_selected_option_order_index
    parameter defaults to None, so a question's first-ever verification
    (no prior to compare against) must be byte-for-byte identical to the
    pre-existing behavior."""
    outcome = decide_verification_outcome(
        solver_result=_solver(selected=2, confidence=0.96),
        deterministic_result=DeterministicCheckResult(checked=True, method="sympy_symbolic_equality", matched_option_order_index=2),
        verifier_result=_verifier(verdict="VERIFIED"),
        verifier_skipped=False,
        existing_correct_option_order_index=2,
    )
    assert outcome.status == "verified"
    assert outcome.canonical_option_order_index == 2


def test_cross_run_solver_disagreement_without_deterministic_proof_is_needs_review():
    """The exact scenario from the task brief: Run 1 -> option 3, Run 2 ->
    option 4, no deterministic proof -> must never silently pick either."""
    outcome = decide_verification_outcome(
        solver_result=_solver(selected=3, confidence=0.98),
        deterministic_result=None,  # not checkable (e.g. conceptual/prose options)
        verifier_result=_verifier(verdict="VERIFIED"),
        verifier_skipped=False,
        existing_correct_option_order_index=3,  # would otherwise have been "verified"
        prior_solver_selected_option_order_index=2,  # disagrees with this run's pick of 3
    )
    assert outcome.status == "needs_review"
    assert outcome.canonical_option_order_index is None
    assert "disagreed across runs" in outcome.reason


def test_cross_run_solver_disagreement_with_deterministic_proof_uses_deterministic_canonical():
    """Same disagreement, but this time deterministic math proves option 3
    is correct — the proof settles it, not either bare solver run."""
    outcome = decide_verification_outcome(
        solver_result=_solver(selected=3, confidence=0.98),
        deterministic_result=DeterministicCheckResult(checked=True, method="sympy_symbolic_equality", matched_option_order_index=3),
        verifier_result=_verifier(verdict="VERIFIED"),
        verifier_skipped=False,
        existing_correct_option_order_index=3,
        prior_solver_selected_option_order_index=2,  # disagrees with this run's pick of 3
    )
    assert outcome.status == "verified"  # deterministic-settled canonical (3) matches stored key (3)
    assert outcome.canonical_option_order_index == 3


def test_cross_run_agreement_is_unaffected_by_the_new_parameter():
    """When the two runs AGREE, the new parameter is a no-op — normal
    verified/needs_review-by-mismatch-with-stored-key logic applies."""
    outcome = decide_verification_outcome(
        solver_result=_solver(selected=2, confidence=0.96),
        deterministic_result=None,
        verifier_result=_verifier(verdict="VERIFIED"),
        verifier_skipped=False,
        existing_correct_option_order_index=2,
        prior_solver_selected_option_order_index=2,  # agrees with this run's pick
    )
    assert outcome.status == "verified"
    assert outcome.canonical_option_order_index == 2


def test_no_existing_correct_option_is_needs_review_not_verified():
    outcome = decide_verification_outcome(
        solver_result=_solver(selected=2, confidence=0.96),
        deterministic_result=None,
        verifier_result=_verifier(verdict="VERIFIED"),
        verifier_skipped=False,
        existing_correct_option_order_index=None,
    )
    assert outcome.status == "needs_review"
    assert outcome.canonical_option_order_index == 2


# --- select_unverified: force_reverify safety guard ---

def test_force_reverify_without_question_ids_raises():
    """Never an implicit mass-reverify — the guard fires before any query
    is even built, so passing a dummy db is safe here."""
    with pytest.raises(ValueError):
        select_unverified(None, None, force_reverify=True, question_ids=None)


def test_force_reverify_with_empty_question_ids_raises():
    with pytest.raises(ValueError):
        select_unverified(None, None, force_reverify=True, question_ids=[])


# --- _verify_one: verifier-only retry (added after the first sample audit
# found a transient verifier failure wastefully re-running the solver) ---

def _pending():
    return _PendingVerification(
        id=uuid.uuid4(), stem_text="stem", options=["opt A", "opt B", "opt C", "opt D"],
        question_type="single_correct", subject="Physics", chapter="ch", topic="top",
        existing_correct_option_order_index=1, crop_bytes=b"fake-png-bytes",
    )


def _low_confidence_solver():
    # Low confidence + conceptual/prose options -> deterministic check
    # never proves a match -> skip_verifier is always False, guaranteeing
    # the verifier actually runs (and can be retried) in these tests.
    return SolverResult(
        derived_answer="opt B", selected_option_order_index=1, reasoning="...",
        confidence=0.5, status="SOLVED", ambiguity_notes="",
    )


def test_verifier_transient_failure_retries_only_verifier_not_solver(monkeypatch):
    solver_calls = {"count": 0}
    verifier_calls = {"count": 0}

    def fake_solve_question(*args, **kwargs):
        solver_calls["count"] += 1
        return _low_confidence_solver(), "fake-solver-model"

    def fake_verify_solution(*args, **kwargs):
        verifier_calls["count"] += 1
        if verifier_calls["count"] == 1:
            raise RuntimeError("503 UNAVAILABLE (transient)")
        return (
            VerifierResult(
                verdict="VERIFIED", reasoning_valid=True, answer_valid=True, selected_option_valid=True,
                confidence=0.9, reason="checked", derived_answer="opt B",
            ),
            "fake-verifier-model",
        )

    monkeypatch.setattr(verification_service, "solve_question", fake_solve_question)
    monkeypatch.setattr(verification_service, "verify_solution", fake_verify_solution)

    pieces = _verify_one(_pending(), None)

    assert solver_calls["count"] == 1  # never recomputed
    assert verifier_calls["count"] == 2  # first attempt failed, second succeeded
    assert pieces["verifier_attempts"] == 2
    assert pieces["verifier_result"].verdict == "VERIFIED"


def test_verifier_permanent_failure_still_only_calls_solver_once(monkeypatch):
    """Even when EVERY local verifier retry is exhausted (raises out of
    _verify_one entirely), the solver must still have been called exactly
    once — the exception is the outer run_concurrent retry's job to handle,
    not a reason to have silently redone the solver already."""
    solver_calls = {"count": 0}
    verifier_calls = {"count": 0}

    def fake_solve_question(*args, **kwargs):
        solver_calls["count"] += 1
        return _low_confidence_solver(), "fake-solver-model"

    def fake_verify_solution(*args, **kwargs):
        verifier_calls["count"] += 1
        raise RuntimeError("503 UNAVAILABLE (persistent)")

    monkeypatch.setattr(verification_service, "solve_question", fake_solve_question)
    monkeypatch.setattr(verification_service, "verify_solution", fake_verify_solution)

    with pytest.raises(RuntimeError):
        _verify_one(_pending(), None)

    assert solver_calls["count"] == 1  # never recomputed, even on total verifier failure
    assert verifier_calls["count"] == verification_service.VERIFIER_MAX_RETRIES + 1


def test_verifier_quota_error_is_not_retried_locally(monkeypatch):
    """A QUOTA-classified failure (429 RESOURCE_EXHAUSTED) must raise
    immediately — retrying a genuinely exhausted quota in place wastes
    attempts for nothing. Only a TRANSIENT failure gets the local retry."""
    from google.genai.errors import ClientError

    solver_calls = {"count": 0}
    verifier_calls = {"count": 0}

    def fake_solve_question(*args, **kwargs):
        solver_calls["count"] += 1
        return _low_confidence_solver(), "fake-solver-model"

    def fake_verify_solution(*args, **kwargs):
        verifier_calls["count"] += 1
        raise ClientError(429, {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": "quota"}})

    monkeypatch.setattr(verification_service, "solve_question", fake_solve_question)
    monkeypatch.setattr(verification_service, "verify_solution", fake_verify_solution)

    with pytest.raises(Exception):
        _verify_one(_pending(), None)

    assert solver_calls["count"] == 1
    assert verifier_calls["count"] == 1  # NOT retried — raised on the first quota failure


def test_verifier_succeeds_first_try_reports_one_attempt(monkeypatch):
    def fake_solve_question(*args, **kwargs):
        return _low_confidence_solver(), "fake-solver-model"

    def fake_verify_solution(*args, **kwargs):
        return (
            VerifierResult(
                verdict="VERIFIED", reasoning_valid=True, answer_valid=True, selected_option_valid=True,
                confidence=0.9, reason="checked", derived_answer="opt B",
            ),
            "fake-verifier-model",
        )

    monkeypatch.setattr(verification_service, "solve_question", fake_solve_question)
    monkeypatch.setattr(verification_service, "verify_solution", fake_verify_solution)

    pieces = _verify_one(_pending(), None)
    assert pieces["verifier_attempts"] == 1
