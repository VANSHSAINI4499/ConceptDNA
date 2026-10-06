from scripts.phase6_repair_live_bank import _fix_explanation, _flat, _stored_form


def test_text_mode_accent_moves_to_math_mode():
    # Live case (e8859dee Q70): KaTeX rejects \ddot inside \text{}.
    old = r"\text{(d) } \begin{matrix} \text{:\ddot{Cl}:} \quad \text{:\ddot{F}:} \end{matrix}"
    new = _fix_explanation(old)
    assert r"\text{:\ddot" not in new
    assert r":\ddot{\text{Cl}}:" in new and r":\ddot{\text{F}}:" in new
    assert r"\text{(d) }" in new  # unrelated \text untouched


def test_explanation_without_the_pattern_is_unchanged():
    s = r"\text{lp} = 8, \ddot{x} = 0"
    assert _fix_explanation(s) == s


def test_stored_form_matches_what_ingestion_stores():
    # Line wraps collapse; the comparison that decides whether a field still
    # holds its original ingested text must agree with ingestion's own
    # normalisation, or a still-garbled field looks "already repaired".
    assert _stored_form("3 and – 4\n2") == _flat("3 and - 4 2")
