"""Coverage for confidence.py's weighted combination and hard caps."""

import pytest

from app.ai_pipeline.local_extraction.confidence import compute_confidence
from app.ai_pipeline.local_extraction.ir import ExtractionError, ExtractionErrorType


def test_compute_confidence_weighted_average_with_no_errors():
    result = compute_confidence(
        text_confidence=1.0, option_confidence=1.0, layout_confidence=1.0,
        formula_confidence=1.0, mapping_confidence=1.0, classification_confidence=1.0,
        errors=[],
    )
    assert result.overall == pytest.approx(1.0)


def test_compute_confidence_reflects_a_weak_component():
    strong = compute_confidence(1.0, 1.0, 1.0, 1.0, 1.0, 1.0, errors=[])
    weak_text = compute_confidence(0.2, 1.0, 1.0, 1.0, 1.0, 1.0, errors=[])
    assert weak_text.overall < strong.overall


def test_missing_stem_caps_overall_regardless_of_other_scores():
    error = ExtractionError(error_type=ExtractionErrorType.MISSING_STEM, message="no stem")
    result = compute_confidence(1.0, 1.0, 1.0, 1.0, 1.0, 1.0, errors=[error])
    assert result.overall <= 0.20


def test_answer_solution_conflict_caps_overall_even_with_perfect_ocr():
    error = ExtractionError(error_type=ExtractionErrorType.ANSWER_SOLUTION_CONFLICT, message="conflict", question_number=1)
    result = compute_confidence(1.0, 1.0, 1.0, 1.0, 1.0, 1.0, errors=[error])
    assert result.overall <= 0.30


def test_answer_mapping_failed_caps_overall():
    error = ExtractionError(error_type=ExtractionErrorType.ANSWER_MAPPING_FAILED, message="no key entry", question_number=1)
    result = compute_confidence(1.0, 1.0, 1.0, 1.0, 1.0, 1.0, errors=[error])
    assert result.overall <= 0.40


def test_multiple_errors_apply_the_lowest_applicable_cap():
    errors = [
        ExtractionError(error_type=ExtractionErrorType.ANSWER_MAPPING_FAILED, message="x", question_number=1),
        ExtractionError(error_type=ExtractionErrorType.MISSING_STEM, message="y", question_number=1),
    ]
    result = compute_confidence(1.0, 1.0, 1.0, 1.0, 1.0, 1.0, errors=errors)
    assert result.overall <= 0.20  # the stricter of the two applicable caps


def test_confidence_breakdown_preserves_each_component():
    result = compute_confidence(0.9, 0.8, 0.7, 0.6, 0.5, 0.4, errors=[])
    assert result.text_confidence == 0.9
    assert result.option_confidence == 0.8
    assert result.layout_confidence == 0.7
    assert result.formula_confidence == 0.6
    assert result.mapping_confidence == 0.5
    assert result.classification_confidence == 0.4


def test_unrelated_error_type_does_not_cap_confidence():
    error = ExtractionError(error_type=ExtractionErrorType.TABLE_RECOGNITION_FAILED, message="table failed")
    result = compute_confidence(1.0, 1.0, 1.0, 1.0, 1.0, 1.0, errors=[error])
    assert result.overall == pytest.approx(1.0)
