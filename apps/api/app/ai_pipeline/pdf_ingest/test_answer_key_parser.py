from app.ai_pipeline.pdf_ingest.answer_key_parser import parse_answer_key


def test_basic_two_subject_answer_key():
    text = (
        "ANSWER KEY\n"
        "(PHYSICS)\n"
        "1.\n(4)\n2.\n(1)\n"
        "(CHEMISTRY)\n"
        "3.\n(2)\n4.\n(3)\n"
    )
    result = parse_answer_key(text, expected_max=4)
    by_number = {a.question_number: a for a in result.answers}
    assert by_number[1].correct_option == 4
    assert by_number[1].subject_hint == "PHYSICS"
    assert by_number[3].correct_option == 2
    assert by_number[3].subject_hint == "CHEMISTRY"
    assert result.duplicate_numbers == []
    assert result.invalid_options == []


def test_duplicate_entries_are_reported_not_silently_merged():
    text = "(PHYSICS)\n1.\n(4)\n1.\n(2)\n"
    result = parse_answer_key(text, expected_max=1)
    assert result.duplicate_numbers == [1]
    # first occurrence kept, per docstring contract
    assert result.answers[0].correct_option == 4
