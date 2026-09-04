from app.ai_pipeline.pdf_ingest.solution_parser import parse_solutions


def test_basic_two_solution_extraction():
    text = (
        "1.\n(4)\nThe SI base unit of luminous intensity is candela.\n"
        "2.\n(1)\nSome other explanation text here.\n"
    )
    results = parse_solutions(text, expected_max=2)
    by_number = {s.question_number: s for s in results}
    assert by_number[1].restated_option == 4
    assert by_number[1].explanation_text == "The SI base unit of luminous intensity is candela."
    assert by_number[2].restated_option == 1


def test_duplicate_anchor_keeps_first_and_flags():
    text = "1.\n(4)\nFirst explanation.\n1.\n(2)\nA stray duplicate.\n"
    results = parse_solutions(text, expected_max=1)
    assert len(results) == 1
    assert results[0].explanation_text.startswith("First explanation")
    assert results[0].needs_review is True


def test_empty_explanation_is_flagged():
    text = "1.\n(4)\n2.\n(1)\nreal text\n"
    results = parse_solutions(text, expected_max=2)
    q1 = next(r for r in results if r.question_number == 1)
    assert q1.explanation_text == ""
    assert q1.needs_review is True
