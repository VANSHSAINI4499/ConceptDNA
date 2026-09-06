"""Real-model integration test for ocr_processor.py (LOCAL_EXTRACTION_PIPELINE.md
§12: "keep model inference out of unit tests... reserve real model calls for
a small marked integration suite"). Not run by default — real PP-OCRv5
inference on a dense two-column exam page took ~225s measured on this
project's dev machine (docs/EXTRACTION_BUILD_LOG.md Phase 4), far too slow
for the normal `pytest -q` loop. Run explicitly with:

    RUN_OCR_INTEGRATION_TESTS=1 pytest -q app/ai_pipeline/local_extraction/test_ocr_processor_integration.py
"""

import os

import fitz
import pytest

from app.ai_pipeline.local_extraction.ocr_processor import low_confidence_blocks, run_ocr

SAMPLE_PDF = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..", "..", "..", "..", "..", "tests", "fixtures", "sample_papers", "ms01_11th_phase2",
    "MS-01_14-Jun-2026_Weekday_11th_Ph-2_Code_466_Questions.pdf",
)

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_OCR_INTEGRATION_TESTS") != "1",
    reason="Real PP-OCRv5 inference — slow (~minutes/page). Set RUN_OCR_INTEGRATION_TESTS=1 to run.",
)


def _render_page_png(page_index: int) -> bytes:
    doc = fitz.open(SAMPLE_PDF)
    page = doc[page_index]
    pix = page.get_pixmap(matrix=fitz.Matrix(250 / 72.0, 250 / 72.0))
    png_bytes = pix.tobytes("png")
    doc.close()
    return png_bytes


def test_run_ocr_recognizes_real_text_on_a_real_exam_page():
    image_bytes = _render_page_png(1)  # page 2 (0-indexed) — confirmed dense two-column content

    blocks = run_ocr(image_bytes, page_number=2)

    assert len(blocks) > 50  # a dense exam page has well over 50 text lines
    all_text = " ".join(b.text for b in blocks)
    # Real, specific content from this real paper — proves actual OCR ran,
    # not a stub or fabricated result.
    assert "SI unit" in all_text or "vernier" in all_text
    assert all(0.0 <= b.confidence <= 1.0 for b in blocks)
    # reading_order must be a real, gapless 0..n-1 assignment
    assert sorted(b.reading_order for b in blocks) == list(range(len(blocks)))


def test_low_confidence_blocks_is_a_strict_subset():
    image_bytes = _render_page_png(1)
    blocks = run_ocr(image_bytes, page_number=2)

    low = low_confidence_blocks(blocks)

    assert len(low) < len(blocks)
    assert all(b in blocks for b in low)
