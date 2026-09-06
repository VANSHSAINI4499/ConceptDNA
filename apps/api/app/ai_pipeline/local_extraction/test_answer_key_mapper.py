"""Coverage for answer_key_mapper.py's real bridge into pdf_ingest's
existing answer_key_parser/solution_parser, plus this module's own
join/conflict-detection logic on top."""

import pytest

from app.ai_pipeline.local_extraction.answer_key_mapper import (
    SolutionPairingError,
    map_answers_and_solutions,
)
from app.ai_pipeline.local_extraction.ir import Document, ExtractionErrorType, Page, TextBlock


def _block(id_, page, order, text) -> TextBlock:
    return TextBlock(id=id_, page=page, bbox=(0, 0, 10, 10), type="text", reading_order=order, confidence=0.95, text=text)


def _doc_from_lines(lines: list[str]) -> Document:
    blocks = [_block(f"b{i}", 1, i, line) for i, line in enumerate(lines)]
    page = Page(page_number=1, width=595, height=842, source="scanned", blocks=blocks)
    return Document(job_id="job-1", file_ref="ref", page_count=1, pages=[page])


def test_map_answers_and_solutions_clean_two_question_document():
    lines = [
        "(PHYSICS)",
        "1. (2)",
        "2. (4)",
        "Hints & Solutions",
        "1. (2) Force equals mass times acceleration, a standard derivation.",
        "2. (4) Energy is conserved in this closed system, as shown above.",
    ]
    doc = _doc_from_lines(lines)

    answers, explanations, errors = map_answers_and_solutions(doc, expected_max=2)

    assert answers == {1: "2", 2: "4"}
    assert 1 in explanations and "Force equals mass" in explanations[1]
    assert errors == []


def test_map_answers_and_solutions_detects_conflict():
    lines = [
        "(PHYSICS)",
        "1. (2)",
        "Hints & Solutions",
        "1. (3) A restated option that disagrees with the answer key above.",
    ]
    doc = _doc_from_lines(lines)

    answers, explanations, errors = map_answers_and_solutions(doc, expected_max=1)

    conflicts = [e for e in errors if e.error_type == ExtractionErrorType.ANSWER_SOLUTION_CONFLICT]
    assert len(conflicts) == 1
    assert conflicts[0].question_number == 1


def test_map_answers_and_solutions_flags_missing_solution_for_a_keyed_question():
    lines = [
        "(PHYSICS)",
        "1. (2)",
        "2. (4)",
        "Hints & Solutions",
        "1. (2) Only question 1 has a real explanation here in this test.",
    ]
    doc = _doc_from_lines(lines)

    answers, explanations, errors = map_answers_and_solutions(doc, expected_max=2)

    mapping_failures = [e for e in errors if e.error_type == ExtractionErrorType.ANSWER_MAPPING_FAILED]
    assert any(e.question_number == 2 for e in mapping_failures)


def test_map_answers_and_solutions_raises_when_hints_header_missing():
    lines = ["(PHYSICS)", "1. (2)", "No hints heading anywhere in this document."]
    doc = _doc_from_lines(lines)

    with pytest.raises(SolutionPairingError):
        map_answers_and_solutions(doc, expected_max=1)
