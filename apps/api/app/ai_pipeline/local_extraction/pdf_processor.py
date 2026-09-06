"""LOCAL_EXTRACTION_PIPELINE.md Phase 3 — PDF ingestion layer: validates the
PDF, classifies each page's text source, and extracts embedded raster images
with their bboxes. Reuses app/ai_pipeline/renderer.py's existing
render_page/extract_text_layer rather than duplicating PyMuPDF plumbing —
this module only adds the per-page classification and raw-image extraction
renderer.py doesn't do.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import fitz

from app.ai_pipeline.local_extraction.ir import Document, ExtractionError, ExtractionErrorType, Page
from app.ai_pipeline.renderer import extract_text_layer, page_count, render_page

# Below this many extractable characters, the "text" on the page is noise
# (a page number, a running header) rather than real question content —
# tuned against the real sample paper's shortest text-bearing pages.
MIN_TEXT_CHARS_FOR_EMBEDDED = 200

# Above this fraction of the page area covered by raster images, the page
# reads as a scan even if a few stray characters extracted (e.g. from a
# corrupted embedded font rendering as garbage glyphs).
SCANNED_IMAGE_COVERAGE_THRESHOLD = 0.5


class PdfValidationError(Exception):
    """Structural failure — not readable, encrypted, or a page count that
    can't be sane (0 pages). Routes the whole document to review, never a
    per-question ambiguity."""


@dataclass(frozen=True)
class PageImage:
    bbox: tuple[float, float, float, float]
    image_bytes: bytes
    ext: str


@dataclass(frozen=True)
class PageAnalysis:
    page: Page
    images: list[PageImage] = field(default_factory=list)


def validate_pdf(pdf_bytes: bytes) -> None:
    """Raises PdfValidationError with a clear reason; never silently accepts
    unreadable input."""
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    except Exception as exc:
        raise PdfValidationError(f"Could not open PDF: {exc}") from exc
    try:
        if doc.is_encrypted:
            raise PdfValidationError("PDF is encrypted/password-protected.")
        if doc.page_count < 1:
            raise PdfValidationError("PDF has no pages.")
    finally:
        doc.close()


def _page_area(width: float, height: float) -> float:
    return max(width * height, 1.0)


def _image_coverage(pdf_bytes: bytes, page_number: int, page_area: float) -> float:
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        page = doc[page_number - 1]
        covered = 0.0
        for img in page.get_images(full=True):
            xref = img[0]
            for rect in page.get_image_rects(xref):
                covered += rect.width * rect.height
        return min(covered / page_area, 1.0)


def _extract_page_images(pdf_bytes: bytes, page_number: int) -> list[PageImage]:
    images: list[PageImage] = []
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        page = doc[page_number - 1]
        for img in page.get_images(full=True):
            xref = img[0]
            rects = page.get_image_rects(xref)
            if not rects:
                continue
            try:
                base = doc.extract_image(xref)
            except Exception:
                continue
            for rect in rects:
                images.append(
                    PageImage(
                        bbox=(rect.x0, rect.y0, rect.x1, rect.y1),
                        image_bytes=base["image"],
                        ext=base["ext"],
                    )
                )
    return images


def classify_page(pdf_bytes: bytes, page_number: int) -> PageAnalysis:
    """Classifies one page as embedded_text / scanned / mixed by measuring
    extractable text density against raster-image page coverage — not a
    guess, a direct measurement of both signals."""
    rendered = render_page(pdf_bytes, page_number, dpi=72)  # dims only; cheap
    text = extract_text_layer(pdf_bytes, page_number)
    page_area = _page_area(rendered.width, rendered.height)
    coverage = _image_coverage(pdf_bytes, page_number, page_area)

    has_real_text = len(text.strip()) >= MIN_TEXT_CHARS_FOR_EMBEDDED
    is_image_heavy = coverage >= SCANNED_IMAGE_COVERAGE_THRESHOLD

    if has_real_text and not is_image_heavy:
        source = "embedded_text"
    elif not has_real_text and is_image_heavy:
        source = "scanned"
    else:
        source = "mixed"

    errors: list[ExtractionError] = []
    if not has_real_text and not is_image_heavy:
        errors.append(
            ExtractionError(
                error_type=ExtractionErrorType.PAGE_PROCESSING_FAILED,
                message=(
                    f"Page {page_number}: neither a usable text layer ({len(text.strip())} chars) "
                    f"nor significant image coverage ({coverage:.0%}) — likely a blank or "
                    "near-blank page."
                ),
                page=page_number,
                severity="warning",
            )
        )

    page = Page(
        page_number=page_number,
        width=float(rendered.width),
        height=float(rendered.height),
        source=source,
        errors=errors,
    )
    images = _extract_page_images(pdf_bytes, page_number)
    return PageAnalysis(page=page, images=images)


def build_document(pdf_bytes: bytes, *, job_id: str, file_ref: str) -> tuple[Document, dict[int, list[PageImage]]]:
    """Validates the PDF and classifies every page. Returns the Document IR
    plus a page_number -> images map (kept separate from the Page model
    since raw image bytes don't belong in a JSON-serializable IR object that
    also gets logged/persisted as metadata)."""
    validate_pdf(pdf_bytes)
    n_pages = page_count(pdf_bytes)

    pages: list[Page] = []
    images_by_page: dict[int, list[PageImage]] = {}
    doc_errors: list[ExtractionError] = []

    for page_number in range(1, n_pages + 1):
        try:
            analysis = classify_page(pdf_bytes, page_number)
        except Exception as exc:
            doc_errors.append(
                ExtractionError(
                    error_type=ExtractionErrorType.PAGE_PROCESSING_FAILED,
                    message=f"Page {page_number}: {exc}",
                    page=page_number,
                    severity="error",
                )
            )
            pages.append(Page(page_number=page_number, width=0.0, height=0.0, source="scanned"))
            images_by_page[page_number] = []
            continue
        pages.append(analysis.page)
        images_by_page[page_number] = analysis.images

    document = Document(job_id=job_id, file_ref=file_ref, page_count=n_pages, pages=pages, errors=doc_errors)
    return document, images_by_page
