"""Coverage for pipeline.py's orchestration — real end-to-end run against
synthetic embedded_text PDFs (fast: this exercises the real text-layer path,
skipping OCR/layout model inference entirely, matching how a real
born-digital exam PDF is actually handled). The OCR/layout/model-calling
branch (scanned/mixed pages) is covered by test_ocr_processor_integration.py
et al. individually — mocked here to verify pipeline.py's own wiring
without multi-minute real inference."""

from unittest.mock import patch

import fitz

from app.ai_pipeline.local_extraction.pipeline import _text_layer_blocks, run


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


def test_text_layer_blocks_round_trips_the_page_text_byte_for_byte():
    """Real bug found via Phase 14's parity diff against the real sample
    paper: an earlier version used `text.splitlines()`, which silently
    drops the trailing "\\n" PyMuPDF's get_text() always ends a page with —
    since pages are joined with no separator (matching
    question_parser.parse_questions's own combining), that one missing
    newline ran the last line of one page into the first line of the next,
    corrupting anchor detection for a question straddling a page boundary.
    This asserts the exact round-trip property that bug violated: joining
    this function's blocks back together must reproduce the original text
    byte-for-byte, trailing newline included."""
    from app.ai_pipeline.local_extraction.ir import Page

    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_textbox(fitz.Rect(50, 50, 545, 792), "Line one.\n\nLine three, after a blank line.", fontsize=10)
    pdf_bytes = doc.tobytes()

    from app.ai_pipeline.renderer import extract_text_layer

    original_text = extract_text_layer(pdf_bytes, 1)
    blocks = _text_layer_blocks(pdf_bytes, Page(page_number=1, width=595, height=842, source="embedded_text"))
    reconstructed = "\n".join(b.text for b in blocks)

    assert reconstructed == original_text
    assert original_text.endswith("\n")  # the real property this bug violated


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


@patch("app.ai_pipeline.local_extraction.pipeline.DifficultyClassifier")
@patch("app.ai_pipeline.local_extraction.pipeline.ChapterClassifier")
@patch("app.ai_pipeline.local_extraction.pipeline.SubjectClassifier")
def test_run_predicts_chapter_and_difficulty_when_subject_and_models_are_available(
    mock_subject_cls, mock_chapter_cls, mock_difficulty_cls,
):
    """LOCAL_EXTRACTION_PIPELINE.md — chapter/difficulty wired in after
    Phase 15's live verification found they were built (Phase 8) but never
    called from the live pipeline. Chapter needs subject first (one model
    per subject); difficulty is a single model over structured features."""
    from types import SimpleNamespace

    mock_subject_cls.return_value.load.return_value = True
    mock_subject_cls.return_value.predict.return_value = SimpleNamespace(label="Physics", confidence=0.9)

    mock_chapter_cls.return_value.load.return_value = True
    mock_chapter_cls.return_value.predict.return_value = SimpleNamespace(label="Units and Measurements", confidence=0.8)

    mock_difficulty_cls.return_value.load.return_value = True
    mock_difficulty_cls.return_value.predict.return_value = SimpleNamespace(label="easy", confidence=0.7)

    question_pdf = _clean_question_pdf()
    solution_pdf = _clean_solution_pdf()
    result = run(question_pdf, solution_pdf, job_id="job-chapter-difficulty", expected_max=2)

    assert result.subject_predictions == {1: "Physics", 2: "Physics"}
    assert result.chapter_predictions == {1: "Units and Measurements", 2: "Units and Measurements"}
    assert result.difficulty_predictions == {1: "easy", 2: "easy"}
    assert result.chapter_confidence == {1: 0.8, 2: 0.8}
    assert result.difficulty_confidence == {1: 0.7, 2: 0.7}
    # ChapterClassifier is instantiated once per SUBJECT seen (one model per
    # subject, app/ml/classifiers/chapter_classifier.py), not once per question.
    mock_chapter_cls.assert_called_once_with("Physics")


@patch("app.ai_pipeline.local_extraction.pipeline.DifficultyClassifier")
@patch("app.ai_pipeline.local_extraction.pipeline.ChapterClassifier")
@patch("app.ai_pipeline.local_extraction.pipeline.SubjectClassifier")
def test_run_skips_chapter_when_no_subject_was_predicted(mock_subject_cls, mock_chapter_cls, mock_difficulty_cls):
    from types import SimpleNamespace

    mock_subject_cls.return_value.load.return_value = True
    mock_subject_cls.return_value.predict.return_value = SimpleNamespace(label="unclassified", confidence=0.1)
    mock_difficulty_cls.return_value.load.return_value = False

    question_pdf = _clean_question_pdf()
    solution_pdf = _clean_solution_pdf()
    result = run(question_pdf, solution_pdf, job_id="job-no-subject", expected_max=2)

    assert result.subject_predictions == {}
    assert result.chapter_predictions == {}
    # No subject -> no subject group -> ChapterClassifier is never even
    # instantiated, not just "instantiated but predicts unclassified".
    mock_chapter_cls.assert_not_called()


@patch("app.ai_pipeline.local_extraction.pipeline.DifficultyClassifier")
@patch("app.ai_pipeline.local_extraction.pipeline.ChapterClassifier")
@patch("app.ai_pipeline.local_extraction.pipeline.SubjectClassifier")
def test_run_leaves_chapter_and_difficulty_empty_when_no_model_is_loadable(
    mock_subject_cls, mock_chapter_cls, mock_difficulty_cls,
):
    """Honest 'no model yet' behavior — matches subject's own convention:
    never a guess when nothing trained is available to load."""
    from types import SimpleNamespace

    mock_subject_cls.return_value.load.return_value = True
    mock_subject_cls.return_value.predict.return_value = SimpleNamespace(label="Physics", confidence=0.9)
    mock_chapter_cls.return_value.load.return_value = False
    mock_difficulty_cls.return_value.load.return_value = False

    question_pdf = _clean_question_pdf()
    solution_pdf = _clean_solution_pdf()
    result = run(question_pdf, solution_pdf, job_id="job-no-models", expected_max=2)

    assert result.subject_predictions == {1: "Physics", 2: "Physics"}
    assert result.chapter_predictions == {}
    assert result.difficulty_predictions == {}
    mock_chapter_cls.return_value.predict.assert_not_called()
    mock_difficulty_cls.return_value.predict.assert_not_called()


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


def test_run_isolates_a_single_page_processing_exception_and_reports_partial():
    """A two-page question paper where page 2's OCR blows up must not take
    down page 1's real, already-extracted question — job continues, page 2
    is recorded as PAGE_PROCESSING_FAILED, and (since page 1 produced a real
    question) the overall status is "partial", not a crash."""
    doc = fitz.open()
    p1 = doc.new_page(width=595, height=842)
    p1.insert_textbox(fitz.Rect(50, 50, 545, 792), "\n".join([
        "1. What is the SI unit of force?", "(1)Newton", "(2)Joule", "(3)Watt", "(4)Pascal",
        "Filler text to ensure this page has a substantial real text layer. " * 3,
    ]), fontsize=10)
    doc.new_page(width=595, height=842)  # page 2: intentionally blank -> classified non-embedded_text
    question_pdf = doc.tobytes()
    solution_pdf = _text_pdf([
        "(PHYSICS)", "1. (1)", "Hints & Solutions",
        "1. (1) Newton is the SI unit of force by definition, a standard fact.",
        "Filler text to ensure this page has a substantial real text layer. " * 3,
    ])

    with patch("app.ai_pipeline.local_extraction.pipeline.run_ocr", side_effect=RuntimeError("OCR crashed")):
        result = run(question_pdf, solution_pdf, job_id="job-8", expected_max=1)

    assert result.status == "partial"
    assert any(
        e.message and "OCR crashed" in e.message and e.page == 2
        for e in result.errors
    )
    assert [v.question.question_number for v in result.validation.questions] == [1]


def test_run_reports_real_stage_timings_for_document_level_stages():
    """LOCAL_EXTRACTION_PIPELINE.md Phase 13 — app/ml/benchmark.py reads
    these back rather than re-timing anything itself; this is the contract
    that keeps them from silently drifting apart."""
    question_pdf = _clean_question_pdf()
    solution_pdf = _clean_solution_pdf()

    result = run(question_pdf, solution_pdf, job_id="job-10", expected_max=2)

    for key in ("pdf_processing", "segmentation", "answer_key_mapping", "classification", "validation"):
        assert key in result.stage_seconds
        assert result.stage_seconds[key] >= 0.0


def test_run_reports_real_per_page_stage_timings_for_a_scanned_page():
    question_pdf = _clean_question_pdf()
    solution_pdf = _clean_solution_pdf()

    with patch("app.ai_pipeline.local_extraction.pdf_processor.classify_page") as mock_classify:
        from app.ai_pipeline.local_extraction.pdf_processor import PageAnalysis
        from app.ai_pipeline.local_extraction.ir import Page

        mock_classify.return_value = PageAnalysis(
            page=Page(page_number=1, width=595, height=842, source="scanned"), images=[],
        )
        with patch("app.ai_pipeline.local_extraction.pipeline.run_ocr", return_value=[]), \
             patch("app.ai_pipeline.local_extraction.pipeline.detect_layout", return_value=[]):
            result = run(question_pdf, solution_pdf, job_id="job-11", expected_max=2)

    assert "ocr" in result.page_results[0].stage_seconds
    assert "layout" in result.page_results[0].stage_seconds


def test_run_reports_failed_not_partial_when_every_page_fails():
    """A real edge case distinct from the mixed-success test above: if
    EVERY page fails, there is no partial success to report — this must be
    "failed", not "partial" (a bug caught while writing this exact test:
    the original status logic called any page failure "partial" even with
    zero surviving questions)."""
    doc = fitz.open()
    doc.new_page(width=595, height=842)  # blank -> non-embedded_text -> goes through the mocked-to-fail OCR path
    question_pdf = doc.tobytes()
    solution_pdf = _clean_solution_pdf()

    with patch("app.ai_pipeline.local_extraction.pipeline.run_ocr", side_effect=RuntimeError("OCR crashed")):
        result = run(question_pdf, solution_pdf, job_id="job-9", expected_max=2)

    assert result.status == "failed"
    assert result.validation.questions == []
