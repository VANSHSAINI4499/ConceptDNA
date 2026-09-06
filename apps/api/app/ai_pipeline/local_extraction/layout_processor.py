"""LOCAL_EXTRACTION_PIPELINE.md Phase 4 — layout_processor: PP-DocLayout
region detection + reading order, merging OCR text into layout regions by
bbox overlap. This is what makes two-column exam papers read correctly —
ocr_processor.py's own reading order is a plain top-to-bottom sort and is
explicitly wrong for two-column pages (verified live: it interleaves column
1 and column 2 line-by-line); this module re-derives reading order from the
detected column layout instead.

Single-model singleton, same reasoning as ocr_processor.py: loading this
model alongside the two OCR models still fits comfortably (~500 MB each,
well under this project's measured available headroom when loaded one at a
time — see docs/EXTRACTION_BUILD_LOG.md Phase 0).
"""

from __future__ import annotations

from app.ai_pipeline.local_extraction.ir import Block, BlockType, TextBlock
from app.core.config import get_settings

_layout_model = None

# PP-DocLayout_plus-L's real label taxonomy (.paddle_models/official_models/
# PP-DocLayout_plus-L/inference.yml) mapped onto this pipeline's own
# BlockType. Labels with no clear NEET-paper equivalent (reference,
# footnote, algorithm, seal) fall back to "text" rather than being dropped.
_LABEL_TO_BLOCK_TYPE: dict[str, BlockType] = {
    "paragraph_title": "title",
    "doc_title": "title",
    "figure_title": "title",
    "image": "image",
    "chart": "image",
    "figure": "image",
    "text": "text",
    "abstract": "text",
    "content": "text",
    "aside_text": "text",
    "reference_content": "text",
    "reference": "text",
    "footnote": "text",
    "algorithm": "text",
    "seal": "text",
    "table": "table",
    "formula": "formula",
    "formula_number": "formula",
    "header": "header",
    "footer": "footer",
    "number": "page_number",
}


def _get_layout_model():
    global _layout_model
    if _layout_model is None:
        import os

        os.environ.setdefault("PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT", "False")
        os.environ.setdefault("PADDLE_PDX_CACHE_HOME", get_settings().paddle_model_dir)

        from paddleocr import LayoutDetection

        _layout_model = LayoutDetection(model_name="PP-DocLayout_plus-L", device=get_settings().layout_device)
    return _layout_model


class LayoutRegion:
    def __init__(self, block_type: BlockType, bbox: tuple[float, float, float, float], confidence: float):
        self.block_type = block_type
        self.bbox = bbox
        self.confidence = confidence


def detect_layout(image, page_number: int) -> list[LayoutRegion]:
    """Real region detection — no heuristic fallback pretending to be a
    model result."""
    if isinstance(image, (bytes, bytearray)):
        import io

        import numpy as np
        from PIL import Image

        image = np.array(Image.open(io.BytesIO(image)).convert("RGB"))

    model = _get_layout_model()
    results = list(model.predict(image))
    if not results:
        return []
    regions: list[LayoutRegion] = []
    for box in results[0].get("boxes", []):
        label = box.get("label", "text")
        block_type = _LABEL_TO_BLOCK_TYPE.get(label, "text")
        x1, y1, x2, y2 = box["coordinate"]
        regions.append(LayoutRegion(block_type, (float(x1), float(y1), float(x2), float(y2)), float(box["score"])))
    return regions


def _overlap_fraction(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    """Fraction of block a's area covered by region b — used to decide
    which layout region an OCR text block belongs to."""
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = b
    ix0, iy0 = max(ax0, bx0), max(ay0, by0)
    ix1, iy1 = min(ax1, bx1), min(ay1, by1)
    if ix1 <= ix0 or iy1 <= iy0:
        return 0.0
    intersection = (ix1 - ix0) * (iy1 - iy0)
    a_area = max((ax1 - ax0) * (ay1 - ay0), 1.0)
    return intersection / a_area


def _column_of(region_bbox: tuple[float, float, float, float], column_splits: list[float]) -> int:
    center_x = (region_bbox[0] + region_bbox[2]) / 2
    for i, split in enumerate(column_splits):
        if center_x < split:
            return i
    return len(column_splits)


def compute_reading_order(regions: list[LayoutRegion], page_width: float) -> list[int]:
    """Returns, for each region, its position in reading order. Detects a
    two-column layout by checking whether region centers cluster into two
    well-separated groups around the page's horizontal midline; falls back
    to a plain top-to-bottom order when the layout doesn't show two clear
    columns (a single-column page, or a page mixing full-width and
    column-width regions)."""
    if not regions:
        return []

    midline = page_width / 2
    left = [r for r in regions if (r.bbox[0] + r.bbox[2]) / 2 < midline]
    right = [r for r in regions if (r.bbox[0] + r.bbox[2]) / 2 >= midline]

    is_two_column = (
        len(left) >= 2 and len(right) >= 2
        and all(r.bbox[2] <= midline * 1.15 for r in left)
        and all(r.bbox[0] >= midline * 0.85 for r in right)
    )

    if is_two_column:
        ordered = sorted(left, key=lambda r: r.bbox[1]) + sorted(right, key=lambda r: r.bbox[1])
    else:
        ordered = sorted(regions, key=lambda r: (r.bbox[1], r.bbox[0]))

    order_index = {id(r): i for i, r in enumerate(ordered)}
    return [order_index[id(r)] for r in regions]


def assign_blocks_to_regions(text_blocks: list[TextBlock], regions: list[LayoutRegion]) -> list[Block]:
    """Reassigns each OCR TextBlock's type and reading_order from whichever
    detected layout region it overlaps most — the actual "merge OCR text
    into layout regions by bbox overlap" step. A text block that overlaps no
    region keeps its OCR-derived type/order (e.g. stray text PP-DocLayout
    didn't box, which still needs to survive into the output, not vanish)."""
    if not regions:
        return list(text_blocks)

    page_width = max((r.bbox[2] for r in regions), default=0.0)
    reading_order_by_region = compute_reading_order(regions, page_width) if page_width else list(range(len(regions)))

    merged: list[Block] = []
    for block in text_blocks:
        best_region = None
        best_overlap = 0.0
        for region in regions:
            overlap = _overlap_fraction(block.bbox, region.bbox)
            if overlap > best_overlap:
                best_overlap = overlap
                best_region = region
        if best_region is not None and best_overlap > 0.5:
            idx = regions.index(best_region)
            new_block = block.model_copy(
                update={"type": best_region.block_type, "reading_order": reading_order_by_region[idx]}
            )
            merged.append(new_block)
        else:
            merged.append(block)

    merged.sort(key=lambda b: b.reading_order)
    return merged
