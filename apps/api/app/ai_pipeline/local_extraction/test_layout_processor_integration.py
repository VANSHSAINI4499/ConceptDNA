"""Real-model integration test for layout_processor.py's detect_layout —
same reasoning/opt-in as test_ocr_processor_integration.py. Run with:

    RUN_OCR_INTEGRATION_TESTS=1 pytest -q app/ai_pipeline/local_extraction/test_layout_processor_integration.py
"""

import os

import fitz
import pytest

from app.ai_pipeline.local_extraction.layout_processor import detect_layout

SAMPLE_PDF = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..", "..", "..", "..", "..", "tests", "fixtures", "sample_papers", "ms01_11th_phase2",
    "MS-01_14-Jun-2026_Weekday_11th_Ph-2_Code_466_Questions.pdf",
)

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_OCR_INTEGRATION_TESTS") != "1",
    reason="Real PP-DocLayout inference. Set RUN_OCR_INTEGRATION_TESTS=1 to run.",
)


def _render_page_png(page_index: int) -> bytes:
    doc = fitz.open(SAMPLE_PDF)
    page = doc[page_index]
    pix = page.get_pixmap(matrix=fitz.Matrix(250 / 72.0, 250 / 72.0))
    png_bytes = pix.tobytes("png")
    doc.close()
    return png_bytes


def test_detect_layout_finds_real_regions_on_a_real_page():
    image_bytes = _render_page_png(1)

    regions = detect_layout(image_bytes, page_number=2)

    assert len(regions) > 0
    assert all(0.0 <= r.confidence <= 1.0 for r in regions)
    assert all(r.bbox[0] < r.bbox[2] and r.bbox[1] < r.bbox[3] for r in regions)
    # A dense exam page should have multiple text regions, not one giant box
    text_like = [r for r in regions if r.block_type in ("text", "title")]
    assert len(text_like) >= 2
