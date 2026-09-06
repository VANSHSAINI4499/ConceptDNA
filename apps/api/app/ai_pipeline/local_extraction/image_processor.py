"""LOCAL_EXTRACTION_PIPELINE.md Phase 5 — image_processor: persists a
diagram/figure region's real pixels via the existing storage helper
(app/core/storage.py) and, if the region contains text (an axis label, a
labeled diagram part), OCRs the crop and attaches that text — never a
fabricated textual description of what the diagram shows.
"""

from __future__ import annotations

import numpy as np
from PIL import Image

from app.ai_pipeline.local_extraction.ir import ImageBlock
from app.ai_pipeline.local_extraction.ocr_processor import run_ocr
from app.core import storage


def _crop_to_png_bytes(image: np.ndarray, bbox: tuple[float, float, float, float]) -> bytes:
    x0, y0, x1, y1 = (int(v) for v in bbox)
    x0, y0 = max(x0, 0), max(y0, 0)
    x1, y1 = max(x1, x0 + 1), max(y1, y0 + 1)
    crop = image[y0:y1, x0:x1]
    import io

    buf = io.BytesIO()
    Image.fromarray(crop).save(buf, format="PNG")
    return buf.getvalue()


def extract_diagram(
    page_image: bytes | np.ndarray, bbox: tuple[float, float, float, float],
    *, page_number: int, block_id: str, job_id: str, image_type: str = "diagram",
) -> ImageBlock:
    """Always returns a block — a diagram with unrecognizable/no text is
    still a real, retrievable image; OCR failure there is not a pipeline
    failure (unlike a formula or table region, where structure IS the
    content)."""
    if isinstance(page_image, (bytes, bytearray)):
        img_array = np.array(Image.open(__import__("io").BytesIO(page_image)).convert("RGB"))
    else:
        img_array = page_image

    png_bytes = _crop_to_png_bytes(img_array, bbox)
    key = storage.diagram_asset_key(job_id, page_number, block_id)
    asset_ref = storage.put_bytes(key, png_bytes, content_type="image/png")

    ocr_text: str | None = None
    try:
        text_blocks = run_ocr(png_bytes, page_number=page_number)
        joined = " ".join(b.text for b in text_blocks if b.text).strip()
        ocr_text = joined or None
    except Exception:
        # A diagram crop with no legible text (a pure graph/photo) is
        # expected to fail OCR often — that's not an extraction error for
        # an image block, the pixels are still real and stored above.
        ocr_text = None

    return ImageBlock(
        id=block_id, page=page_number, bbox=bbox, reading_order=0, confidence=1.0,
        asset_ref=asset_ref, image_type=image_type, ocr_text=ocr_text,
    )
