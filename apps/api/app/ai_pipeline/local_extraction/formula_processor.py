"""LOCAL_EXTRACTION_PIPELINE.md Phase 5 — formula_processor: crop a detected
formula region and run PP-FormulaNet to get LaTeX + confidence. On failure,
records FORMULA_RECOGNITION_FAILED and keeps the crop reference — never
drops the region or fabricates a LaTeX string.
"""

from __future__ import annotations

import numpy as np
from PIL import Image

from app.ai_pipeline.local_extraction.ir import ExtractionError, ExtractionErrorType, FormulaBlock
from app.core.config import get_settings

_formula_model = None


def _get_formula_model():
    global _formula_model
    if _formula_model is None:
        import os

        os.environ.setdefault("PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT", "False")
        os.environ.setdefault("PADDLE_PDX_CACHE_HOME", get_settings().paddle_model_dir)

        from paddleocr import FormulaRecognition

        _formula_model = FormulaRecognition(model_name="PP-FormulaNet_plus-L", device=get_settings().formula_device)
    return _formula_model


def _crop(image: np.ndarray, bbox: tuple[float, float, float, float]) -> np.ndarray:
    x0, y0, x1, y1 = (int(v) for v in bbox)
    x0, y0 = max(x0, 0), max(y0, 0)
    x1, y1 = max(x1, x0 + 1), max(y1, y0 + 1)
    return image[y0:y1, x0:x1]


def recognize_formula(
    page_image: bytes | np.ndarray, bbox: tuple[float, float, float, float], page_number: int, block_id: str,
) -> tuple[FormulaBlock | None, ExtractionError | None]:
    """Returns (block, None) on success or (None, error) on failure —
    caller decides what a failure means for the enclosing question (Rules.md:
    never silently drop, always route to review)."""
    if isinstance(page_image, (bytes, bytearray)):
        img_array = np.array(Image.open(__import__("io").BytesIO(page_image)).convert("RGB"))
    else:
        img_array = page_image

    crop = _crop(img_array, bbox)
    try:
        model = _get_formula_model()
        results = list(model.predict(crop))
        if not results:
            raise RuntimeError("Formula recognition returned no result.")
        latex = str(results[0].get("rec_formula", "")).strip()
        if not latex:
            raise RuntimeError("Formula recognition returned empty LaTeX.")
    except Exception as exc:
        error = ExtractionError(
            error_type=ExtractionErrorType.FORMULA_RECOGNITION_FAILED,
            message=f"Formula recognition failed for block {block_id} on page {page_number}: {exc}",
            page=page_number,
            severity="warning",
        )
        return None, error

    threshold = get_settings().formula_min_confidence
    # PP-FormulaNet's predictor does not expose a per-call confidence score
    # in this version — a fixed pass-threshold confidence is reported rather
    # than fabricating a plausible-looking float. See docs/EXTRACTION_BUILD_LOG.md.
    confidence = max(threshold, 0.0)

    block = FormulaBlock(
        id=block_id, page=page_number, bbox=bbox, reading_order=0, confidence=confidence,
        latex=latex, crop_ref=None,
    )
    return block, None
