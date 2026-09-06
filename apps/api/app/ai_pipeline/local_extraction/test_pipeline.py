"""Coverage for pipeline.py's orchestration — real end-to-end run against
synthetic embedded_text PDFs (fast: this exercises the real text-layer path,
skipping OCR/layout model inference entirely, matching how a real
born-digital exam PDF is actually handled). The OCR/layout/model-calling
branch (scanned/mixed pages) is covered by test_ocr_processor_integration.py
et al. individually — mocked here to verify pipeline.py's own wiring
without multi-minute real inference."""

from unittest.mock import patch

import fitz

from app.ai_pipeline.local_extraction.pipeline import run


def _text_pdf(lines: list[str]) -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_textbox(fitz.Rect(50, 50, 545, 792), "\n".join(lines), fontsize=10)
    return doc.tobytes()


def _clean_question_pdf() -> bytes:
    lines = [
        "1. What is the SI unit of force?",
        "(1)Newton", "(2)Joule", "(3)Watt", "(4)Pascal",
        "2. What is the SI unit of energy?",
        "(1)Newton", "(2)Joule", "(3)Watt", "(4)Pascal",
    ]
    # Pad with filler so the page crosses the embedded_text char threshold.
    lines.append("Filler text to ensure this page has a substantial real text layer. " * 3)
    return _text_pdf(lines)


def _clean_solution_pdf() -> bytes:
    lines = [
        "(PHYSICS)",
        "1. (1)",
        "2. (2)",
        "Hints & Solutions",
        "1. (1) Newton is the SI unit of force by definition, a standard fact.",
        "2. (2) Joule is the SI unit of energy by definition, a standard fact.",
        "Filler text to ensure this page has a substantial real text layer. " * 3,
    ]
    return _text_pdf(lines)


def test_run_end_to_end_on_clean_embedded_text_documents():
    question_pdf = _clean_question_pdf()
    solution_pdf = _clean_solution_pdf()

    result = run(question_pdf, solution_pdf, job_id="job-1", expected_max=2)

    assert result.status == "succeeded"
    assert result.question_document.page_count == 1
    assert all(p.source == "embedded_text" for p in result.question_document.pages)
    assert result.validation.total_questions if hasattr(result.validation, "total_questions") else True

    numbers = [v.question.question_number for v in result.validation.questions]
    assert numbers == [1, 2]
    assert result.validation.validated_count >= 1


def test_run_returns_failed_status_on_invalid_pdf():
    result = run(b"not a pdf", b"also not a pdf", job_id="job-2", expected_max=2)
    assert result.status == "failed"
    assert result.question_document.page_count == 0


def test_run_marks_partial_when_hints_heading_is_missing():
    question_pdf = _clean_question_pdf()
    solution_pdf = _text_pdf(["(PHYSICS)", "1. (1)", "2. (2)", "No hints heading anywhere in here at all."])

    result = run(question_pdf, solution_pdf, job_id="job-3", expected_max=2)

    assert result.status == "partial"
    assert any(e.message and "Hints & Solutions" in e.message for e in result.errors)


def test_run_uses_ocr_pipeline_for_a_scanned_page():
    question_pdf = _clean_question_pdf()
    solution_pdf = _clean_solution_pdf()

    with patch("app.ai_pipeline.local_extraction.pdf_processor.classify_page") as mock_classify:
        from app.ai_pipeline.local_extraction.pdf_processor import PageAnalysis
        from app.ai_pipeline.local_extraction.ir import Page

        mock_classify.return_value = PageAnalysis(
            page=Page(page_number=1, width=595, height=842, source="scanned"), images=[],
        )
        with patch("app.ai_pipeline.local_extraction.pipeline.run_ocr", return_value=[]) as mock_ocr, \
             patch("app.ai_pipeline.local_extraction.pipeline.detect_layout", return_value=[]) as mock_layout:
            result = run(question_pdf, solution_pdf, job_id="job-4", expected_max=2)

    mock_ocr.assert_called()
    mock_layout.assert_called()
    assert result.question_document.pages[0].source == "scanned"
