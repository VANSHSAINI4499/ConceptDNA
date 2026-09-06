"""LOCAL_EXTRACTION_PIPELINE.md Phase 4 — OCR: PP-OCRv5 text detection +
recognition over a page image, producing TextBlocks.

Deliberately uses the individual `TextDetection`/`TextRecognition` model
classes, not the `PaddleOCR` convenience pipeline — see
docs/EXTRACTION_BUILD_LOG.md's Phase 0 finding: loading several models
simultaneously (as the combined pipelines do) exceeded this project's dev
machine's available memory, while each model in isolation (~500 MB) did
not. Models are process-wide singletons, created lazily on first use and
never reloaded per page/task (`worker_process_init`-style: the first call
in a process pays the ~5s load cost, every later call in that same process
reuses the same instance).

For `embedded_text` pages, prefer the existing text layer
(app/ai_pipeline/renderer.extract_text_layer) — this module is the fallback/
validation path for `scanned`/`mixed` pages (Phase 3's classification), and
is also directly benchmarkable on any page independent of that choice.
"""

from __future__ import annotations

import numpy as np
from PIL import Image

from app.ai_pipeline.local_extraction.ir import TextBlock
from app.core.config import get_settings

_detector = None
_recognizer = None
_cropper = None


def _get_models():
    global _detector, _recognizer, _cropper
    if _detector is None:
        import os

        os.environ.setdefault("PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT", "False")
        os.environ.setdefault("PADDLE_PDX_CACHE_HOME", get_settings().paddle_model_dir)

        from paddlex.inference.pipelines.components.common.crop_image_regions import CropByPolys
        from paddleocr import TextDetection, TextRecognition

        device = get_settings().ocr_device
        _detector = TextDetection(model_name="PP-OCRv5_server_det", device=device)
        _recognizer = TextRecognition(model_name="PP-OCRv5_server_rec", device=device)
        _cropper = CropByPolys(det_box_type="quad")
    return _detector, _recognizer, _cropper


def _poly_to_bbox(poly) -> tuple[float, float, float, float]:
    xs = [float(p[0]) for p in poly]
    ys = [float(p[1]) for p in poly]
    return (min(xs), min(ys), max(xs), max(ys))


def run_ocr(image: bytes | np.ndarray, page_number: int) -> list[TextBlock]:
    """Detects and recognizes every text line on one page image. Reading
    order here is a plain top-to-bottom/left-to-right sort by bbox — the
    real, layout-aware reading order (two-column papers) is assigned by
    layout_processor.py, which re-numbers reading_order after merging these
    blocks into detected layout regions."""
    detector, recognizer, cropper = _get_models()

    if isinstance(image, (bytes, bytearray)):
        pil_image = Image.open(__import__("io").BytesIO(image)).convert("RGB")
        img_array = np.array(pil_image)
    else:
        img_array = image

    det_results = list(detector.predict(img_array))
    if not det_results:
        return []
    det = det_results[0]
    polys = det.get("dt_polys", [])
    det_scores = det.get("dt_scores", [])
    if len(polys) == 0:
        return []

    crops = cropper(det.get("input_img", img_array), polys)
    rec_results = list(recognizer.predict(crops))

    blocks: list[TextBlock] = []
    for i, (poly, rec) in enumerate(zip(polys, rec_results)):
        text = (rec.get("rec_text") or "").strip()
        rec_score = float(rec.get("rec_score") or 0.0)
        det_score = float(det_scores[i]) if i < len(det_scores) else rec_score
        confidence = min(rec_score, det_score)
        blocks.append(
            TextBlock(
                id=f"p{page_number}-ocr-{i}",
                page=page_number,
                bbox=_poly_to_bbox(poly),
                type="text",
                reading_order=0,  # placeholder, set below
                confidence=confidence,
                text=text,
            )
        )

    blocks.sort(key=lambda b: (round(b.bbox[1] / 20), b.bbox[0]))
    for order, block in enumerate(blocks):
        block.reading_order = order

    return blocks


def low_confidence_blocks(blocks: list[TextBlock]) -> list[TextBlock]:
    threshold = get_settings().ocr_min_confidence
    return [b for b in blocks if b.confidence < threshold]
