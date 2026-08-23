"""Unit coverage for the symbolic-equivalence checker — pure functions, no
DB/AI, so this runs instantly and is the regression guard for the exact
real bug that motivated the whole verification architecture.
"""

from app.ai_pipeline.deterministic_verifier import verify_deterministic


def test_kc_regression_derived_answer_matches_only_the_correct_option():
    """The exact real question: solver derives 9M^2/28 (option index 3,
    0-based — the 4th printed option), stored key was wrongly on M^2/7
    (option index 2). This must report option 3, never option 2."""
    options = [
        (0, r"\frac{27M^3}{28}"),
        (1, r"\frac{28M^3}{27}"),
        (2, r"\frac{M^2}{7}"),
        (3, r"\frac{9M^2}{28}"),
    ]
    result = verify_deterministic(r"\frac{9M^2}{28}", options)
    assert result.checked is True
    assert result.matched_option_order_index == 3


def test_kc_regression_wrong_answer_does_not_match_stored_key():
    """Same option set, but explicitly confirms the OLD stored answer
    (M^2/7) is NOT symbolically equal to the derived 9M^2/28 — this is the
    literal proof the old integrity checker never produced."""
    options = [(2, r"\frac{M^2}{7}"), (3, r"\frac{9M^2}{28}")]
    result = verify_deterministic(r"\frac{9M^2}{28}", options)
    assert result.checked is True
    assert result.matched_option_order_index != 2


def test_algebraically_equivalent_but_differently_written_forms_match():
    """9M^2/28 and (3M/2)^2 * (1/28) * (4/M) ... simplified differently —
    use a simpler equivalence: 2/4 and 1/2 should match even though written
    differently, proving this is real symbolic equivalence, not string
    matching."""
    options = [(0, "1/2"), (1, "1/3")]
    result = verify_deterministic("2/4", options)
    assert result.checked is True
    assert result.matched_option_order_index == 0


def test_plain_numeric_options_still_work():
    options = [(0, "4"), (1, "12"), (2, "14"), (3, "26")]
    result = verify_deterministic("14", options)
    assert result.checked is True
    assert result.matched_option_order_index == 2


def test_no_option_matches_returns_checked_true_with_no_match():
    options = [(0, r"\frac{M^2}{7}"), (1, r"\frac{9M^2}{28}")]
    result = verify_deterministic("M**5", options)
    assert result.checked is True
    assert result.matched_option_order_index is None


def test_unparseable_derived_answer_returns_checked_false():
    """A prose/conceptual answer ("Deoxyribose") — never guess."""
    options = [(0, "Deoxyribose"), (1, "Ribose")]
    result = verify_deterministic("Deoxyribose", options)
    assert result.checked is False


def test_malformed_latex_returns_checked_false_not_a_guess():
    # Unbalanced/unknown LaTeX command — must bail, not attempt a partial parse.
    result = verify_deterministic(r"\unknownlatexcommand{M}", [(0, "M")])
    assert result.checked is False


def test_reserved_sympy_names_dont_collide():
    """A variable literally named E (energy) or I (current) must not
    silently resolve to sympy's Euler's-number/imaginary-unit constants."""
    options = [(0, "E/2"), (1, "E/3")]
    result = verify_deterministic("E/2", options)
    assert result.checked is True
    assert result.matched_option_order_index == 0


def test_mix_of_parseable_and_unparseable_options():
    options = [(0, "M**2/7"), (1, "some prose option with spaces")]
    result = verify_deterministic("M**2/7", options)
    assert result.checked is True
    assert result.matched_option_order_index == 0
    assert 1 in result.unparseable_option_order_indices


# --- \text{} unit-annotation support (added after the first sample audit
# found this suppressing coverage on real answers like "4.50\text{ J}") ---

def test_text_unit_annotation_matches_same_unit():
    """The exact real-bank shape that motivated this fix."""
    options = [(0, r"4.50\text{ J}"), (1, r"5.00\text{ J}")]
    result = verify_deterministic(r"4.50\text{ J}", options)
    assert result.checked is True
    assert result.matched_option_order_index == 0


def test_text_unit_kj_matches_same_unit():
    options = [(0, r"100\text{ kJ}"), (1, r"200\text{ kJ}")]
    result = verify_deterministic(r"100\text{ kJ}", options)
    assert result.checked is True
    assert result.matched_option_order_index == 0


def test_expressions_without_units_still_work_unaffected():
    """No regression: plain numeric/algebraic comparison with no \\text{}
    anywhere must behave exactly as before."""
    options = [(0, "4"), (1, "12"), (2, "14"), (3, "26")]
    result = verify_deterministic("14", options)
    assert result.checked is True
    assert result.matched_option_order_index == 2


def test_multiple_units_across_options_never_falsely_equated():
    """Same printed number, different units, across the option set — must
    NEVER be treated as a match just because the digits look the same."""
    options = [(0, r"4.50\text{ J}"), (1, r"4.50\text{ N}")]
    result = verify_deterministic(r"4.50\text{ J}", options)
    assert result.checked is True
    assert result.matched_option_order_index == 0  # only the J option, never the N one
    assert 1 in result.unparseable_option_order_indices  # unit-incompatible, not silently matched


def test_genuinely_different_numeric_expressions_with_same_unit_do_not_match():
    """Same unit, genuinely different magnitude — must still correctly
    report no match, proving the unit-stripping doesn't paper over a real
    numeric difference."""
    options = [(0, r"4.50\text{ J}"), (1, r"9.00\text{ J}")]
    result = verify_deterministic(r"5.00\text{ J}", options)
    assert result.checked is True
    assert result.matched_option_order_index is None


def test_unsupported_text_content_is_rejected_not_guessed():
    """A \\text{} block that isn't a plain unit token (chemical state
    annotation, punctuation, multiple words) must make the WHOLE expression
    unparseable — never blindly stripped."""
    result = verify_deterministic(r"4.50\text{ (aq.) }", [(0, "4.50")])
    assert result.checked is False


def test_text_block_with_only_whitespace_is_harmless():
    """An empty/whitespace-only \\text{} (e.g. from \\text{ } used as a thin
    space) carries no unit info and shouldn't block parsing."""
    options = [(0, r"4.50\text{ }")]
    result = verify_deterministic("4.50", options)
    assert result.checked is True
    assert result.matched_option_order_index == 0


def test_inconsistent_units_within_a_single_expression_is_rejected():
    """Two different unit words inside the SAME expression is internally
    contradictory — never guess which one is right."""
    result = verify_deterministic(r"4.50\text{ J} + 2\text{ N}", [(0, "4.50")])
    assert result.checked is False


def test_derived_answer_without_unit_never_matches_option_with_unit():
    """A bare number on one side and a unit-bearing option on the other are
    NOT the same claim — must not be silently equated."""
    options = [(0, r"4.50\text{ J}")]
    result = verify_deterministic("4.50", options)
    assert result.checked is False  # nothing was safely comparable
    assert 0 in result.unparseable_option_order_indices
