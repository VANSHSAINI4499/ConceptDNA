from app.ai_pipeline.pdf_ingest.answer_key_parser import ParsedAnswer
from app.ai_pipeline.pdf_ingest.subject_assignment import assign_subjects


def test_header_detected_answers_win_over_fallback():
    answers = [ParsedAnswer(1, 4, "PHYSICS"), ParsedAnswer(2, 1, "CHEMISTRY")]
    results = assign_subjects(answers, expected_max=2)
    by_number = {r.question_number: r for r in results}
    assert by_number[1].subject == "Physics"
    assert by_number[1].source == "answer_key_header"
    assert by_number[1].needs_review is False
    assert by_number[2].subject == "Chemistry"


def test_missing_answer_falls_back_to_fixed_range_and_flags_review():
    answers = [ParsedAnswer(1, 4, "PHYSICS")]  # question 2 has no answer-key entry at all
    results = assign_subjects(answers, expected_max=2, fixed_range_fallback={"Physics": (1, 2)})
    q2 = next(r for r in results if r.question_number == 2)
    assert q2.subject == "Physics"
    assert q2.source == "fixed_range_fallback"
    assert q2.needs_review is True


def test_no_signal_at_all_is_unresolved_never_a_guess():
    results = assign_subjects([], expected_max=1)
    q1 = results[0]
    assert q1.subject is None
    assert q1.source == "unresolved"
    assert q1.needs_review is True
