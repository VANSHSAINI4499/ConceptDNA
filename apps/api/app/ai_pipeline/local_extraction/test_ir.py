"""Coverage for the Canonical IR (LOCAL_EXTRACTION_PIPELINE.md §2) — mostly
shape/validation checks since these are plain Pydantic models with no I/O."""

from app.ai_pipeline.local_extraction.ir import (
    ConfidenceBreakdown,
    Document,
    ExtractionError,
    ExtractionErrorType,
    FormulaBlock,
    Page,
    ParsedQuestion,
    TableBlock,
)


def test_page_defaults_to_empty_blocks_and_errors():
    page = Page(page_number=1, width=595.0, height=842.0, source="embedded_text")
    assert page.blocks == []
    assert page.errors == []


def test_formula_block_carries_latex_and_defaults_type():
    block = FormulaBlock(
        id="f1", page=1, bbox=(0, 0, 10, 10), reading_order=3, confidence=0.9, latex=r"\frac{1}{2}",
    )
    assert block.type == "formula"
    assert block.latex == r"\frac{1}{2}"


def test_table_block_preserves_structured_rows_not_flattened_text():
    block = TableBlock(
        id="t1", page=2, bbox=(0, 0, 100, 50), reading_order=5, confidence=0.8,
        rows=[["a", "b"], ["c", "d"]], html="<table></table>", n_rows=2, n_cols=2,
    )
    assert block.rows == [["a", "b"], ["c", "d"]]


def test_extraction_error_defaults_to_error_severity():
    err = ExtractionError(error_type=ExtractionErrorType.MISSING_STEM, message="no stem found", page=4)
    assert err.severity == "error"


def test_document_aggregates_pages_and_errors():
    doc = Document(job_id="job-1", file_ref="s3://bucket/key.pdf", page_count=1, pages=[
        Page(page_number=1, width=1.0, height=1.0, source="scanned"),
    ])
    assert doc.page_count == 1
    assert doc.pages[0].source == "scanned"


def test_parsed_question_confidence_breakdown_is_bounded():
    pq = ParsedQuestion(
        question_number=7, stem="What is X?",
        confidence=ConfidenceBreakdown(
            text_confidence=0.9, layout_confidence=0.8, option_confidence=0.95, overall=0.7,
        ),
    )
    assert 0.0 <= pq.confidence.overall <= 1.0
