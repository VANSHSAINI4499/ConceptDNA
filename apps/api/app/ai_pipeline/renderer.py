"""PDF → page images.

Vision-first extraction reads rendered page images, not the PDF text layer.
Verified against the sample NEET paper: the text layer loses word spacing,
drops radicals/superscripts, detaches option markers from their values, and
interleaves the two-column reading order. The rendered image does not.
"""

from dataclasses import dataclass

import fitz


@dataclass(frozen=True)
class RenderedPage:
    page_number: int  # 1-indexed, matches what a human sees
    png_bytes: bytes
    width: int
    height: int


def page_count(pdf_bytes: bytes) -> int:
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        return doc.page_count


def render_page(pdf_bytes: bytes, page_number: int, dpi: int) -> RenderedPage:
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        page = doc[page_number - 1]
        pix = page.get_pixmap(dpi=dpi)
        return RenderedPage(
            page_number=page_number,
            png_bytes=pix.tobytes("png"),
            width=pix.width,
            height=pix.height,
        )


def render_all(pdf_bytes: bytes, dpi: int):
    """Yields pages lazily — an 18-page paper at 200 DPI is ~8 MB of PNG, and
    a worker shouldn't hold an entire paper in memory to process it."""
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        for index in range(doc.page_count):
            pix = doc[index].get_pixmap(dpi=dpi)
            yield RenderedPage(
                page_number=index + 1,
                png_bytes=pix.tobytes("png"),
                width=pix.width,
                height=pix.height,
            )


def extract_text_layer(pdf_bytes: bytes, page_number: int) -> str:
    """The raw text layer — a cross-check/dedup signal ONLY, never the source
    of question content (Rules.md). Reliable enough for fuzzy duplicate
    detection; not reliable enough to grade a student on.
    """
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        return doc[page_number - 1].get_text()
