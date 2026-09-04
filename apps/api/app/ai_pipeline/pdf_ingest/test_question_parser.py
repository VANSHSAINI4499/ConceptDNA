from app.ai_pipeline.pdf_ingest.question_parser import parse_questions


def _pages(*texts):
    return [(i + 1, t) for i, t in enumerate(texts)]


def test_basic_two_question_extraction():
    page = (
        "1.\n"
        "The SI unit for luminous intensity is:\n"
        "(1) Mole\n"
        "(2) Kelvin\n"
        "(3) Ampere\n"
        "(4) Candela\n"
        "2.\n"
        "What is the value of pi approximately?\n"
        "(1) 3.14\n"
        "(2) 2.71\n"
        "(3) 1.61\n"
        "(4) 1.41\n"
    )
    results = parse_questions(_pages(page), expected_max=2)
    assert [q.question_number for q in results] == [1, 2]
    assert results[0].stem_text == "The SI unit for luminous intensity is:"
    assert [o.text for o in results[0].options] == ["Mole", "Kelvin", "Ampere", "Candela"]
    assert not results[0].needs_review


def test_general_instructions_list_does_not_shadow_real_question_number():
    """Regression: a numbered instructions list sharing 1..9 with the real
    questions must never win the anchor for a real question number — a real
    bug this exact fixture surfaced (page 1's cover-page instructions vs.
    page 2's real question 8)."""
    cover_page = (
        "GENERAL INSTRUCTIONS:\n"
        "1.\nFill in your details.\n"
        "2.\nDo not open early.\n"
        "8.\nUse a blue or black pen only.\n"
        "9.\nHand over the sheet at the end.\n"
    )
    real_page = (
        "8.\n"
        "A real physics question about vernier calipers.\n"
        "(1) 2.05 cm\n"
        "(2) 3.05 cm\n"
        "(3) 4.05 cm\n"
        "(4) 5.05 cm\n"
    )
    results = parse_questions(_pages(cover_page, real_page), expected_max=180)
    q8 = next(q for q in results if q.question_number == 8)
    assert "vernier" in q8.stem_text
    assert len(q8.options) == 4


def test_bare_decimal_fragment_does_not_get_mistaken_for_an_anchor():
    """Regression: a garbled-math block isolating a decimal like '17.81'
    onto its own line (no letters on that line) must not be treated as a
    question anchor and truncate the real question's option window."""
    page = (
        "28.\n"
        "The sides are (\n)\n17.81\n0.6 m\nand more text.\n"
        "(1) option one\n"
        "(2) option two\n"
        "(3) option three\n"
        "(4) option four\n"
    )
    results = parse_questions(_pages(page), expected_max=28)
    q28 = next(q for q in results if q.question_number == 28)
    assert len(q28.options) == 4
    assert q28.options[-1].text == "option four"


def test_out_of_sequence_question_is_recorded_as_signal_but_not_a_review_reason():
    """Stream-position order != printed-number order is normal on the real
    document family (2-column layout; a figure displaces its question in
    the text stream). The printed number is trusted and nothing is
    misassigned, so `sequence_anomaly` stays as a record-level signal but
    must NOT add a review reason or force needs_review — it was firing
    three false positives per real displacement and depressing confidence
    on correctly-parsed rows (fixture Q9/Q8/Q18, Q143)."""
    page = (
        "1.\nFirst question stem.\n(1) a\n(2) b\n(3) c\n(4) d\n"
        "3.\nThird question, appearing before the second in the stream.\n(1) a\n(2) b\n(3) c\n(4) d\n"
        "2.\nSecond question, appearing after the third.\n(1) a\n(2) b\n(3) c\n(4) d\n"
    )
    results = parse_questions(_pages(page), expected_max=3)
    by_number = {q.question_number: q for q in results}
    assert by_number[2].stem_text.startswith("Second question")
    assert by_number[2].sequence_anomaly is True
    assert by_number[2].needs_review is False
    assert not any("sequence" in r.lower() for r in by_number[2].review_reasons)
    assert not any("sequence" in r.lower() for r in by_number[3].review_reasons)


def test_partial_option_extraction_is_flagged_not_silently_dropped():
    """Plan §5: a partially-extracted record must still be persisted
    (flagged), never silently dropped or presented as a clean success."""
    page = "5.\nA question whose options never got extracted cleanly.\n(1) only one option present\n"
    results = parse_questions(_pages(page), expected_max=5)
    assert len(results) == 1
    q5 = results[0]
    assert len(q5.options) == 1
    assert q5.needs_review is True
    assert any("only 1 of 4" in r for r in q5.review_reasons)


def test_option_marker_sharing_a_line_with_the_previous_option_is_still_split():
    """Regression: a real bug found and fixed live — when option (N+1)'s
    marker shares a physical text line with option N's tail (triggered by
    math notation like degrees/plus-minus disrupting the normal
    one-option-per-line layout), the old line-start-only regex silently
    absorbed the next option's marker and text into the current one. Real
    example this fixture surfaced: '30 degC 0.5 degC (4) 70 degC 1 degC'
    as a single line, where (3) and (4) share it."""
    page = (
        "13.\n"
        "A temperature difference question stem.\n"
        "(1) 30 degC 1 degC\n"
        "(2) 70 degC 0.5 degC\n"
        "(3) 30 degC 0.5 degC (4) 70 degC 1 degC\n"
    )
    results = parse_questions(_pages(page), expected_max=13)
    q13 = next(q for q in results if q.question_number == 13)
    assert [o.order_index for o in q13.options] == [1, 2, 3, 4]
    assert q13.options[2].text == "30 degC 0.5 degC"
    assert q13.options[3].text == "70 degC 1 degC"


def test_option_text_naturally_containing_a_parenthesized_number_is_not_resplit():
    """The inverse of the above — real, correct content like 'Both (1) and
    (2)' inside the LAST option must never be mistaken for a missing (5)th
    option or cause any re-splitting. Confirmed real on this fixture
    (questions 137/150/151/155/168 all have genuine option text of exactly
    this shape)."""
    page = (
        "137.\n"
        "A multi-statement question stem.\n"
        "(1) Statement A only\n"
        "(2) Statement B only\n"
        "(3) Neither A nor B\n"
        "(4) Both (1) and (2)\n"
    )
    results = parse_questions(_pages(page), expected_max=137)
    q137 = next(q for q in results if q.question_number == 137)
    assert [o.text for o in q137.options] == [
        "Statement A only", "Statement B only", "Neither A nor B", "Both (1) and (2)",
    ]
    assert not any("only" in r and "4" in r for r in q137.review_reasons)


def test_interleaved_two_column_option_order_is_not_mis_split():
    """Regression: a real bug I introduced fixing the same-line-merge case
    above, found only by diffing the fixed parser's output against the
    real fixture before persisting anything (question 143). Some questions
    print options in a 2-column grid, so the raw text stream reads them
    interleaved out of numeric order: "(1)...(3)...(2)...(4)...". Each one
    DOES start its own line here — a naive "search for 2 starting after
    wherever 1 was found" treats the intervening "(3)" as an obstacle and
    wrongly swallows it into option 1's content. Every marker that already
    starts its own line, in any order, must be trusted as-is."""
    page = (
        "143.\n"
        "Which cells secrete fibres and modified polysaccharides?\n"
        "(1) Mast cells\n"
        "(3) Basophils\n"
        "(2) Eosinophils\n"
        "(4) Fibroblasts\n"
    )
    results = parse_questions(_pages(page), expected_max=143)
    q143 = next(q for q in results if q.question_number == 143)
    by_index = {o.order_index: o.text for o in q143.options}
    assert by_index == {1: "Mast cells", 2: "Eosinophils", 3: "Basophils", 4: "Fibroblasts"}


def test_last_question_trailing_boilerplate_is_truncated_not_absorbed():
    """Regression: a real bug found and fixed live — the very last question
    in a document has no next question to bound its last option, so it
    previously absorbed everything to end-of-document, including the real
    source paper's own footer (a repeated-symbol separator line, then a
    QR-code prompt, app links, and a helpline notice with a URL). Real
    example: question 180 of the MS-01 fixture, the paper's actual last
    question."""
    page = (
        "180.\n"
        "A multi-statement question stem.\n"
        "(1) A and C\n"
        "(2) C only\n"
        "(3) B and C\n"
        "(4) B and D\n"
        "\n\n\n■■■\n\n\n"
        "Scan this QR code to provide feedback on the Examination Paper\n"
        "PW Web/App - https://smart.link/7wwosivoicgd4\n"
    )
    results = parse_questions(_pages(page), expected_max=180)
    q180 = next(q for q in results if q.question_number == 180)
    assert q180.options[3].text == "B and D"
    assert "QR code" not in q180.options[3].text
    assert "smart.link" not in q180.options[3].text
    # The truncation still happens; but when it leaves a clean, non-empty
    # option the separator was exactly what it looked like — nothing real
    # was cut — so it is NOT a review reason (was a permanent
    # false-positive on the fixture's real Q180).
    assert q180.needs_review is False
    assert not any("boilerplate" in r for r in q180.review_reasons)


def test_trailing_boilerplate_that_swallows_the_whole_option_is_flagged():
    """The safety net the previous test relaxes: if truncating the footer
    leaves the last option EMPTY, real content may have started at/after
    the separator — that still needs human eyes."""
    page = (
        "180.\n"
        "A stem.\n"
        "(1) a\n(2) b\n(3) c\n"
        "(4) ■■■ https://smart.link/xyz\n"
    )
    results = parse_questions(_pages(page), expected_max=180)
    q180 = next(q for q in results if q.question_number == 180)
    assert q180.options[3].text == ""
    assert q180.needs_review is True
    assert any("boilerplate" in r for r in q180.review_reasons)
