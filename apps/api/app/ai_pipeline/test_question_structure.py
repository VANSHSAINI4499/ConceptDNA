from app.ai_pipeline.question_structure import (
    classify_and_extract,
    classify_structure,
    compute_intro_text,
    extract_structured_content,
    resolve_question_type,
)

# Real stem_text samples pulled verbatim from the live question bank
# (2026-09-17), used because the regex patterns were tuned against real
# paper phrasing, not synthetic text.
STATEMENT_PAIR_STEM = (
    "Two statements are given below:    Statement I: All organisms are composed of  cells."
    "    Statement II: Some organisms are composed of a  single cell and are called unicellular"
    " organisms.    In the light of the above statements, choose the  most appropriate answer"
    " from the options given  below."
)
ASSERTION_REASON_STEM = (
    "Given below are two statements: one is labelled as  Assertion A and the other is labelled"
    " as Reason R:    Assertion A: Cell junctions are only found in  epithelial tissues."
    "    Reason R: In animal tissue, cell junction provide  structural and functional link"
    " between its individual  cells.    In the light of the above statements, choose the "
    " correct answer from the options given below:"
)
MATCH_FOLLOWING_STEM = (
    "Match List-I with List-II  List-I  List-II  (A)  3 H O+  (I)  Tetrahedral  (B)  2 ClO−"
    "  (II)  Trigonal bipyramidal  (C)  4 NH+  (III)  Angular  (D)  5 PCl  (IV)  Pyramidal"
    "    Choose the correct answer from the options given  below:"
)
IMAGE_DEPENDENT_STEM = (
    "The figure shows three different flight paths for a ball projected from ground level. "
    "We can ignore air resistance."
)
PLAIN_STEM = "What is the SI unit of force?"
AMBIGUOUS_STEM = (
    "Given below are two statements: one is labelled as Assertion A and the other is labelled"
    " as Reason R: Assertion A: as shown in the figure, the block is in equilibrium."
    " Reason R: The net force on the block is zero."
)


def test_plain_question_is_single_correct():
    assert classify_structure(PLAIN_STEM) == ["single_correct"]
    qtype, reasons = resolve_question_type(PLAIN_STEM)
    assert qtype == "single_correct"
    assert reasons == []


def test_statement_pair_detected_and_structured():
    qtype, structured, reasons = classify_and_extract(STATEMENT_PAIR_STEM)
    assert qtype == "statement_pair"
    assert reasons == []
    assert structured == {
        "statements": [
            "All organisms are composed of  cells.",
            "Some organisms are composed of a  single cell and are called unicellular organisms.",
        ]
    }


def test_assertion_reason_detected_and_structured():
    qtype, structured, reasons = classify_and_extract(ASSERTION_REASON_STEM)
    assert qtype == "assertion_reason"
    assert reasons == []
    assert structured == {
        "assertion": "Cell junctions are only found in  epithelial tissues.",
        "reason": (
            "In animal tissue, cell junction provide  structural and functional link "
            "between its individual  cells."
        ),
    }


def test_match_following_detected_and_structured():
    qtype, structured, reasons = classify_and_extract(MATCH_FOLLOWING_STEM)
    assert qtype == "match_following"
    assert reasons == []
    assert structured == {
        "list_i": {"A": "3 H O+", "B": "2 ClO−", "C": "4 NH+", "D": "5 PCl"},
        "list_ii": {"I": "Tetrahedral", "II": "Trigonal bipyramidal", "III": "Angular", "IV": "Pyramidal"},
    }


def test_image_dependent_from_has_figure_flag():
    qtype, structured, reasons = classify_and_extract("A plain-looking stem with no figure phrasing.", True)
    assert qtype == "image_dependent"
    assert structured is None
    assert reasons == []


def test_image_dependent_from_text_phrasing_alone():
    qtype, _structured, _reasons = classify_and_extract(IMAGE_DEPENDENT_STEM, False)
    assert qtype == "image_dependent"


def test_specific_structural_type_wins_over_coincidental_figure_mention():
    # Real ambiguous case from the live bank: an assertion/reason question
    # that also mentions a figure. The structural type must win — never
    # silently fall back to single_correct just because two patterns fired.
    qtype, structured, reasons = classify_and_extract(AMBIGUOUS_STEM)
    assert qtype == "assertion_reason"
    assert reasons == []
    assert structured is not None


def test_genuine_ambiguity_falls_back_honestly_never_silently():
    matches = classify_structure(STATEMENT_PAIR_STEM + " " + ASSERTION_REASON_STEM)
    assert "statement_pair" in matches and "assertion_reason" in matches
    qtype, reasons = resolve_question_type(STATEMENT_PAIR_STEM + " " + ASSERTION_REASON_STEM)
    assert qtype == "single_correct"
    assert reasons and "ambiguous structure" in reasons[0]


def test_match_following_with_missing_list_i_content_bails_honestly():
    # Real gap from the live bank: List-I content lost upstream (e.g. a
    # dropped chemical structure image) — must never fabricate a pairing.
    stem = (
        "Match List-I with List-II:  List-I  List-II  (A)    (I)  First order reaction"
        "  (B)    (II)  Zero order reaction  (C)    (III) Second order reaction"
        "  (D)    (IV) Third order reaction    Choose the correct answer from the options given below:"
    )
    qtype, structured, reasons = classify_and_extract(stem)
    assert qtype == "match_following"
    assert structured is None
    assert reasons and "could not be confidently parsed" in reasons[0]


def test_match_following_with_non_parenthesized_labels_bails_honestly():
    # A real table-format variant ("A." instead of "(A)") this parser
    # deliberately doesn't handle — must bail, not guess.
    stem = (
        "Match the List-I with List-II.    List - I    List - II  A.  Phenol + neutral FeCl3"
        "  I.  No reaction  B.  Phenol + Br2(aq)  II.  Violet colour  C. Phenol + NaHCO3"
        "  III.  White precipitate  D.  Picric acid + NaHCO3  IV.  CO2 gas is evolved"
        "    Choose the correct answer from the options given  below;"
    )
    qtype, structured, reasons = classify_and_extract(stem)
    assert qtype == "match_following"
    assert structured is None
    assert reasons


def test_extract_structured_content_returns_none_for_single_correct():
    assert extract_structured_content("single_correct", PLAIN_STEM) is None


def test_extract_structured_content_returns_none_for_image_dependent():
    assert extract_structured_content("image_dependent", IMAGE_DEPENDENT_STEM) is None


def test_multi_statement_count_detected_via_three_statements():
    stem = (
        "Statement I: A is true. Statement II: B is true. Statement III: C is true. "
        "How many of the above statements are correct?"
    )
    qtype, structured, reasons = classify_and_extract(stem)
    assert qtype == "multi_statement_count"
    assert reasons == []
    assert structured == {"statements": ["A is true.", "B is true.", "C is true."]}


def test_empty_stem_text_is_single_correct_not_an_error():
    assert classify_and_extract("") == ("single_correct", None, [])
    assert classify_and_extract(None) == ("single_correct", None, [])


def test_intro_text_cuts_before_the_duplicated_content_match_following():
    assert compute_intro_text("match_following", MATCH_FOLLOWING_STEM) == "Match List-I with List-II  List-I  List-II"


def test_intro_text_cuts_before_the_duplicated_content_assertion_reason():
    assert compute_intro_text("assertion_reason", ASSERTION_REASON_STEM) == (
        "Given below are two statements: one is labelled as  Assertion A and the other is labelled"
        " as Reason R:"
    )


def test_intro_text_cuts_before_the_duplicated_content_statement_pair():
    assert compute_intro_text("statement_pair", STATEMENT_PAIR_STEM) == "Two statements are given below:"


def test_intro_text_is_none_when_no_boundary_found():
    assert compute_intro_text("match_following", PLAIN_STEM) is None
    assert compute_intro_text("single_correct", PLAIN_STEM) is None
    assert compute_intro_text("assertion_reason", "") is None
