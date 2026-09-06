"""Coverage for the Phase 3 PDF ingestion layer — page classification and
image extraction. Uses the real sample paper for the embedded_text case
(the only real fixture available) and small, real, synthesized PDFs (built
directly with PyMuPDF, not fakes) for the scanned/mixed cases, since no
scanned sample exists in the repo yet.
"""

import os

import fitz
import pytest

from app.ai_pipeline.local_extraction.pdf_processor import (
    PdfValidationError,
    build_document,
    classify_page,
    validate_pdf,
)

SAMPLE_PDF = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..", "..", "..", "..", "..", "tests", "fixtures", "sample_papers", "ms01_11th_phase2",
    "MS-01_14-Jun-2026_Weekday_11th_Ph-2_Code_466_Questions.pdf",
)


def _read_sample() -> bytes:
    with open(SAMPLE_PDF, "rb") as f:
        return f.read()


def _text_only_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    # insert_textbox wraps across the page — insert_text at a single point
    # clips to whatever fits on one line, which understates real text length.
    page.insert_textbox(
        fitz.Rect(50, 50, 545, 792), "Q1. What is the SI unit of force? " * 20, fontsize=11,
    )
    return doc.tobytes()


def _scanned_style_pdf() -> bytes:
    """A page with no text at all and one raster image covering nearly the
    whole page — a real, valid PDF, just synthesized to exercise the
    'scanned' branch since no real scanned sample exists in the repo."""
    import io

    from PIL import Image

    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    img = Image.new("RGB", (595, 842), color=(200, 200, 200))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    page.insert_image(fitz.Rect(0, 0, 595, 842), stream=buf.getvalue())
    return doc.tobytes()


def _blank_pdf() -> bytes:
    doc = fitz.open()
    doc.new_page(width=595, height=842)
    return doc.tobytes()


def test_validate_pdf_accepts_real_sample():
    validate_pdf(_read_sample())  # does not raise


def test_validate_pdf_rejects_garbage_bytes():
    with pytest.raises(PdfValidationError):
        validate_pdf(b"not a pdf")


def test_classify_page_real_sample_is_embedded_text():
    analysis = classify_page(_read_sample(), 2)
    assert analysis.page.source == "embedded_text"
    assert analysis.page.width > 0 and analysis.page.height > 0


def test_classify_page_text_only_synthetic_pdf_is_embedded_text():
    analysis = classify_page(_text_only_pdf(), 1)
    assert analysis.page.source == "embedded_text"


def test_classify_page_image_only_synthetic_pdf_is_scanned():
    analysis = classify_page(_scanned_style_pdf(), 1)
    assert analysis.page.source == "scanned"
    assert len(analysis.images) == 1


def test_classify_page_blank_pdf_flags_a_processing_warning():
    analysis = classify_page(_blank_pdf(), 1)
    assert analysis.page.source == "mixed"
    assert any(e.severity == "warning" for e in analysis.page.errors)


def test_build_document_classifies_every_real_page():
    document, images_by_page = build_document(_read_sample(), job_id="job-1", file_ref="s3://bucket/key.pdf")
    assert document.page_count == 16
    assert len(document.pages) == 16
    assert all(p.source == "embedded_text" for p in document.pages)
    assert set(images_by_page.keys()) == {p.page_number for p in document.pages}


def test_build_document_raises_on_invalid_pdf():
    with pytest.raises(PdfValidationError):
        build_document(b"garbage", job_id="job-2", file_ref="s3://bucket/key2.pdf")
