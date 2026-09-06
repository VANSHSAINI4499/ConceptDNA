"""Coverage for validator.py — fingerprinting, missing-answer detection,
and validated/flagged routing against the real extraction_review_threshold."""

import pytest

from app.ai_pipeline.local_extraction.ir import ExtractionError, ExtractionErrorType, Option, ParsedQuestion
from app.ai_pipeline.local_extraction.validator import validate_questions
from app.ai_pipeline.pdf_ingest.fingerprint import compute_fingerprint
from app.core import config


@pytest.fixture(autouse=True)
def _reset_settings():
    yield
    config.get_settings.cache_clear()


def _question(number, stem="What is the SI unit of force?", options=None) -> ParsedQuestion:
    options = options or [
        Option(label="1", text="Newton", order=1),
        Option(label="2", text="Joule", order=2),
        Option(label="3", text="Watt", order=3),
        Option(label="4", text="Pascal", order=4),
    ]
    return ParsedQuestion(question_number=number, stem=stem, options=options, source_pages=[2])


def test_clean_question_with_high_confidence_is_validated():
    q = _question(1)
    summary = validate_questions(
        [q], correct_answers={1: "1"}, explanations={1: "F=ma, standard derivation."},
        mapping_errors=[], page_ocr_confidence={2: 0.95}, layout_confidence_by_page={2: 0.9},
        classification_confidence_by_question={1: 0.9},
    )
    assert summary.validated_count == 1
    assert summary.questions[0].status == "validated"


def test_missing_correct_answer_is_flagged():
    q = _question(1)
    summary = validate_questions(
        [q], correct_answers={}, explanations={}, mapping_errors=[],
        page_ocr_confidence={2: 0.95}, layout_confidence_by_page={2: 0.9},
    )
    assert summary.flagged_count == 1
    errors = summary.questions[0].errors
    assert any(e.error_type == ExtractionErrorType.MISSING_CORRECT_ANSWER for e in errors)


def test_low_ocr_confidence_page_gets_flagged():
    q = _question(1)
    summary = validate_questions(
        [q], correct_answers={1: "1"}, explanations={1: "explanation"}, mapping_errors=[],
        page_ocr_confidence={2: 0.10}, layout_confidence_by_page={2: 0.10},
        classification_confidence_by_question={1: 0.1},
    )
    assert summary.questions[0].status == "flagged"


def test_in_batch_duplicate_is_detected():
    q1 = _question(1)
    q2 = _question(2, stem=q1.stem, options=q1.options)  # identical content, different number
    summary = validate_questions(
        [q1, q2], correct_answers={1: "1", 2: "1"}, explanations={1: "e", 2: "e"},
        mapping_errors=[], page_ocr_confidence={2: 0.9}, layout_confidence_by_page={2: 0.9},
    )
    assert summary.duplicate_count == 1
    assert summary.questions[1].is_duplicate is True
    assert summary.questions[0].is_duplicate is False


def test_existing_bank_duplicate_is_detected():
    q = _question(1)
    fingerprint = compute_fingerprint(q.stem, [o.text for o in q.options])
    summary = validate_questions(
        [q], correct_answers={1: "1"}, explanations={1: "e"}, mapping_errors=[],
        page_ocr_confidence={2: 0.9}, layout_confidence_by_page={2: 0.9},
        existing_fingerprints=frozenset([fingerprint]),
    )
    assert summary.questions[0].is_duplicate is True
    assert any(e.error_type == ExtractionErrorType.NEAR_DUPLICATE_QUESTION for e in summary.questions[0].errors)


def test_upstream_mapping_error_is_carried_through_and_caps_confidence():
    q = _question(1)
    conflict = ExtractionError(
        error_type=ExtractionErrorType.ANSWER_SOLUTION_CONFLICT, message="disagreement", question_number=1,
    )
    summary = validate_questions(
        [q], correct_answers={1: "1"}, explanations={1: "e"}, mapping_errors=[conflict],
        page_ocr_confidence={2: 0.95}, layout_confidence_by_page={2: 0.95},
        classification_confidence_by_question={1: 0.95},
    )
    assert summary.questions[0].confidence.overall <= 0.30
    assert summary.questions[0].status == "flagged"


def test_blocking_error_severity_flags_even_with_high_confidence_inputs():
    q = _question(1)
    q.errors.append(
        ExtractionError(error_type=ExtractionErrorType.MISSING_STEM, message="x", question_number=1, severity="error")
    )
    summary = validate_questions(
        [q], correct_answers={1: "1"}, explanations={1: "e"}, mapping_errors=[],
        page_ocr_confidence={2: 0.99}, layout_confidence_by_page={2: 0.99},
        classification_confidence_by_question={1: 0.99},
    )
    assert summary.questions[0].status == "flagged"
