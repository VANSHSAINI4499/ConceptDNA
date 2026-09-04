from app.ai_pipeline.pdf_ingest.mapping import MappedOption, MappedQuestion, MappingResult
from app.ai_pipeline.pdf_ingest.pairing import PairingOutcome, PairingResult
from app.ai_pipeline.pdf_ingest.validation import validate_extraction

PAIRED = PairingResult(PairingOutcome.PAIRED, 1.0, 0, 1, ["ok"])
NOT_PAIRED = PairingResult(PairingOutcome.PAIRING_REVIEW_REQUIRED, 0.2, None, None, ["mismatch"])


def _clean_question(n: int, stem: str = "some stem") -> MappedQuestion:
    return MappedQuestion(
        question_number=n,
        standard="11th",
        subject="Physics",
        subject_source="answer_key_header",
        stem_text=stem,
        options=[MappedOption(1, "a", False), MappedOption(2, "b", True), MappedOption(3, "c", False), MappedOption(4, "d", False)],
        explanation_text="an explanation",
        source_page=2,
        answer_mapping_confidence=1.0,
        needs_review=False,
        review_reasons=[],
    )


def _mapping(questions: list[MappedQuestion]) -> MappingResult:
    return MappingResult(standard_used="11th", standard_mismatch=False, standard_mismatch_reason=None, questions=questions)


def test_clean_question_validates_with_no_failures():
    result = validate_extraction(_mapping([_clean_question(1)]), PAIRED, expected_max=1)
    assert result.needs_review_count == 0
    assert result.validated_count == 1
    assert result.paper_level_errors == []


def test_check2_missing_options_flagged():
    q = _clean_question(1)
    q = MappedQuestion(**{**q.__dict__, "options": q.options[:2]})
    result = validate_extraction(_mapping([q]), PAIRED, expected_max=1)
    assert 2 in result.outcomes[0].checks_failed


def test_check3_no_correct_option_marked_flagged():
    q = _clean_question(1)
    options = [MappedOption(i, "x", False) for i in range(1, 5)]
    q = MappedQuestion(**{**q.__dict__, "options": options})
    result = validate_extraction(_mapping([q]), PAIRED, expected_max=1)
    assert 3 in result.outcomes[0].checks_failed


def test_check4_no_explanation_flagged():
    q = _clean_question(1)
    q = MappedQuestion(**{**q.__dict__, "explanation_text": None, "review_reasons": ["no solution/explanation for this number"]})
    result = validate_extraction(_mapping([q]), PAIRED, expected_max=1)
    assert 4 in result.outcomes[0].checks_failed


def test_check5_missing_subject_flagged():
    q = _clean_question(1)
    q = MappedQuestion(**{**q.__dict__, "subject": None})
    result = validate_extraction(_mapping([q]), PAIRED, expected_max=1)
    assert 5 in result.outcomes[0].checks_failed


def test_check6_unexplained_gap_is_a_paper_level_error():
    # question 2 has literally nothing (empty stem, no options, no explanation)
    empty = MappedQuestion(2, "11th", None, "unresolved", "", [], None, None, 0.0, True, ["missing everything"])
    result = validate_extraction(_mapping([_clean_question(1), empty]), PAIRED, expected_max=2)
    assert any("2" in e for e in result.paper_level_errors)


def test_check7_duplicate_content_flagged_within_batch():
    q1 = _clean_question(1, stem="Exact same question text")
    q2 = _clean_question(2, stem="Exact same question text")
    result = validate_extraction(_mapping([q1, q2]), PAIRED, expected_max=2)
    assert result.duplicate_count == 1  # first occurrence is not itself a duplicate
    dup_outcome = next(o for o in result.outcomes if o.is_duplicate)
    assert dup_outcome.question_number == 2
    assert dup_outcome.duplicate_of == 1


def test_check7_duplicate_against_existing_bank_fingerprint():
    from app.ai_pipeline.pdf_ingest.fingerprint import compute_fingerprint

    q1 = _clean_question(1, stem="Already in the bank")
    existing = frozenset({compute_fingerprint(q1.stem_text, [o.text for o in q1.options])})
    result = validate_extraction(_mapping([q1]), PAIRED, expected_max=1, existing_fingerprints=existing)
    assert result.outcomes[0].is_duplicate is True
    assert result.outcomes[0].duplicate_of == "existing_bank"


def test_check8_missing_source_page_flagged():
    q = _clean_question(1)
    q = MappedQuestion(**{**q.__dict__, "source_page": None})
    result = validate_extraction(_mapping([q]), PAIRED, expected_max=1)
    assert 8 in result.outcomes[0].checks_failed


def test_check9_low_confidence_flagged():
    q = _clean_question(1)
    q = MappedQuestion(**{**q.__dict__, "answer_mapping_confidence": 0.3})
    result = validate_extraction(_mapping([q]), PAIRED, expected_max=1)
    assert 9 in result.outcomes[0].checks_failed


def test_check10_unpaired_documents_is_a_paper_level_error():
    result = validate_extraction(_mapping([_clean_question(1)]), NOT_PAIRED, expected_max=1)
    assert result.paper_level_errors != []


def test_solution_side_corruption_forces_review_but_is_not_a_check9_failure():
    """fix (a): a question whose STEM/options extracted cleanly but whose
    worked SOLUTION is math-corrupted must NOT fail check 9 (the
    question's own extraction-confidence check) — the thing a student
    answers is fine. It is still surfaced: explanation_quality is
    "corrupted" and validation_status is "needs_review" (feeding the
    4b-ii vision-recovery queue), so nothing ships silently. This
    replaces the earlier behaviour where any "[solution]" reason tripped
    check 9 and read as low question confidence."""
    q = _clean_question(1)
    q = MappedQuestion(
        **{
            **q.__dict__,
            "review_reasons": ["[solution] 6 private-use-area glyph(s)"],
            "explanation_quality": "corrupted",
        }
    )
    outcome = validate_extraction(_mapping([q]), PAIRED, expected_max=1).outcomes[0]
    assert 9 not in outcome.checks_failed
    assert outcome.checks_failed == []
    assert outcome.explanation_quality == "corrupted"
    assert outcome.validation_status == "needs_review"


def test_empty_explanation_forces_review_via_quality_not_only_check4():
    q = _clean_question(1)
    q = MappedQuestion(
        **{
            **q.__dict__,
            "explanation_text": None,
            "explanation_quality": "empty",
            "review_reasons": ["no solution/explanation for this number"],
        }
    )
    outcome = validate_extraction(_mapping([q]), PAIRED, expected_max=1).outcomes[0]
    assert 9 not in outcome.checks_failed
    assert outcome.explanation_quality == "empty"
    assert outcome.validation_status == "needs_review"


def test_check3_flags_answer_key_solution_disagreement():
    q = _clean_question(1)
    q = MappedQuestion(
        **{**q.__dict__, "review_reasons": ["answer key (2) and solution's own restated option (4) disagree"]}
    )
    result = validate_extraction(_mapping([q]), PAIRED, expected_max=1)
    assert 3 in result.outcomes[0].checks_failed
