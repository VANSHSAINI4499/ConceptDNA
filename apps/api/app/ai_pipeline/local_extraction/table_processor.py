"""LOCAL_EXTRACTION_PIPELINE.md Phase 5 — table_processor: SLANet table-
structure recognition (structure tokens + cell bboxes) combined with this
pipeline's own OCR (ocr_processor.run_ocr) to fill in real cell text —
never flattened to plain text, always structured rows/cells + HTML.

Deliberately does NOT use paddleocr's `TableRecognitionPipelineV2` — that
convenience pipeline loads 9 models at once (layout detection, table
classification, both wired/wireless structure+cell-detection variants, doc
orientation/unwarping, OCR det/rec), which is exactly the memory pattern
that OOM-killed PPStructureV3 in Phase 0. This module loads exactly one
table-structure model and reuses the OCR models ocr_processor.py already
manages as singletons.

Known simplification (stated, not hidden): SLANet's `bbox` list is ordered
to line up with the structure token stream's non-empty `<td>` cells, but
this module fills each detected cell by nearest-OCR-block-center matching
rather than reproducing PaddleOCR's own internal token-order pairing
byte-for-byte — correct for the common case (one text run per cell), and a
disclosed limitation for a cell containing multiple separate text runs.
"""

from __future__ import annotations

import html
import re

import numpy as np
from PIL import Image

from app.ai_pipeline.local_extraction.ir import ExtractionError, ExtractionErrorType, TableBlock
from app.ai_pipeline.local_extraction.ocr_processor import run_ocr
from app.core.config import get_settings

_table_model = None

_CELL_TAG_RE = re.compile(r"<td[^>]*>")


def _get_table_model():
    global _table_model
    if _table_model is None:
        import os

        os.environ.setdefault("PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT", "False")
        os.environ.setdefault("PADDLE_PDX_CACHE_HOME", get_settings().paddle_model_dir)

        from paddleocr import TableStructureRecognition

        # SLANet_plus handles both wired and borderless tables reasonably
        # well without needing the separate wired/wireless classifier +
        # two structure models the full pipeline loads.
        _table_model = TableStructureRecognition(model_name="SLANet_plus", device=get_settings().layout_device)
    return _table_model


def _crop(image: np.ndarray, bbox: tuple[float, float, float, float]) -> np.ndarray:
    x0, y0, x1, y1 = (int(v) for v in bbox)
    x0, y0 = max(x0, 0), max(y0, 0)
    x1, y1 = max(x1, x0 + 1), max(y1, y0 + 1)
    return image[y0:y1, x0:x1]


def _cell_center(bbox_4pt) -> tuple[float, float]:
    xs = [p[0] for p in bbox_4pt]
    ys = [p[1] for p in bbox_4pt]
    return (sum(xs) / len(xs), sum(ys) / len(ys))


def _nearest_text(cell_center: tuple[float, float], ocr_blocks) -> str:
    if not ocr_blocks:
        return ""
    best, best_dist = None, float("inf")
    for block in ocr_blocks:
        bx = (block.bbox[0] + block.bbox[2]) / 2
        by = (block.bbox[1] + block.bbox[3]) / 2
        dist = (bx - cell_center[0]) ** 2 + (by - cell_center[1]) ** 2
        if dist < best_dist:
            best, best_dist = block, dist
    return best.text if best else ""


def recognize_table(
    page_image: bytes | np.ndarray, bbox: tuple[float, float, float, float], page_number: int, block_id: str,
) -> tuple[TableBlock | None, ExtractionError | None]:
    if isinstance(page_image, (bytes, bytearray)):
        img_array = np.array(Image.open(__import__("io").BytesIO(page_image)).convert("RGB"))
    else:
        img_array = page_image

    crop_offset = (bbox[0], bbox[1])
    crop = _crop(img_array, bbox)

    try:
        model = _get_table_model()
        results = list(model.predict(crop))
        if not results:
            raise RuntimeError("Table structure recognition returned no result.")
        result = results[0]
        structure_tokens: list[str] = list(result.get("structure", []))
        cell_bboxes = list(result.get("bbox", []))
        if not structure_tokens:
            raise RuntimeError("Table structure recognition returned no structure tokens.")
    except Exception as exc:
        error = ExtractionError(
            error_type=ExtractionErrorType.TABLE_RECOGNITION_FAILED,
            message=f"Table recognition failed for block {block_id} on page {page_number}: {exc}",
            page=page_number,
            severity="warning",
        )
        return None, error

    ocr_blocks = run_ocr(crop, page_number=page_number)

    cell_texts = []
    for cell_bbox in cell_bboxes:
        center = _cell_center(cell_bbox)
        cell_texts.append(_nearest_text(center, ocr_blocks))

    html_parts: list[str] = []
    rows: list[list[str]] = []
    current_row: list[str] = []
    cell_index = 0
    for token in structure_tokens:
        if token in ("<tr>", "</tr>", "<table>", "</table>", "<thead>", "</thead>", "<tbody>", "</tbody>"):
            if token == "</tr>" and current_row:
                rows.append(current_row)
                current_row = []
            html_parts.append(token)
            continue
        if _CELL_TAG_RE.match(token):
            html_parts.append(token)
            continue
        if token == "</td>":
            text = cell_texts[cell_index] if cell_index < len(cell_texts) else ""
            # Real OCR'd text, not admin-authored — but still untrusted
            # input, and this HTML is rendered as markup (KaTeX/table
            # display) in the admin Review Queue. Escape before
            # interpolating into the HTML string; `rows` (structured, never
            # rendered as HTML) keeps the raw text.
            html_parts.append(html.escape(text))
            html_parts.append(token)
            current_row.append(text)
            cell_index += 1
            continue
        html_parts.append(token)

    html_str = "".join(html_parts)
    n_rows = len(rows)
    n_cols = max((len(r) for r in rows), default=0)

    if n_rows == 0:
        error = ExtractionError(
            error_type=ExtractionErrorType.TABLE_RECOGNITION_FAILED,
            message=f"Table block {block_id} on page {page_number}: structure parsed but produced 0 rows.",
            page=page_number,
            severity="warning",
        )
        return None, error

    absolute_bbox = (bbox[0], bbox[1], bbox[2], bbox[3])
    block = TableBlock(
        id=block_id, page=page_number, bbox=absolute_bbox, reading_order=0, confidence=0.8,
        rows=rows, html=html_str, n_rows=n_rows, n_cols=n_cols,
    )
    return block, None
