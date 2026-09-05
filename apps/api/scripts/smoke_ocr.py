"""LOCAL_EXTRACTION_PIPELINE.md Phase 0 exit criterion: loads PP-OCRv5 +
PP-StructureV3 (and PP-FormulaNet via PPStructureV3's formula recognition)
and runs them on one rendered page from a real sample paper, printing
detected block types, one recognized text line, one LaTeX string (if any),
and one table (if any). CPU by default — no CUDA assumed.

Usage: python scripts/smoke_ocr.py path/to/sample.pdf [page_number]
"""

import os
import sys

# Must be set before paddlex is imported anywhere (paddleocr depends on it) —
# paddlex reads this once at import time to pick its model cache directory.
os.environ.setdefault("PADDLE_PDX_CACHE_HOME", os.path.abspath("./.paddle_models"))
# oneDNN's CPU op fusion crashes on this model/op combination on this
# machine (NotImplementedError in onednn_instruction.cc converting a PIR
# double-array attribute) — falls back to plain Paddle CPU inference, which
# is slower but correct. See docs/EXTRACTION_BUILD_LOG.md Phase 0.
os.environ.setdefault("PADDLE_PDX_ENABLE_MKLDNN_BYDEFAULT", "False")

import fitz  # PyMuPDF

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.core.config import get_settings  # noqa: E402


def render_page(pdf_path: str, page_number: int, dpi: int) -> str:
    doc = fitz.open(pdf_path)
    page = doc[page_number]
    zoom = dpi / 72.0
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom))
    out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_smoke_page.png")
    pix.save(out_path)
    doc.close()
    return out_path


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python scripts/smoke_ocr.py path/to/sample.pdf [page_number]")
        sys.exit(1)

    pdf_path = sys.argv[1]
    page_number = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    settings = get_settings()

    print(f"Rendering page {page_number} of {pdf_path} at {settings.pdf_render_dpi} DPI...")
    image_path = render_page(pdf_path, page_number, settings.pdf_render_dpi)
    print(f"Rendered to {image_path}")

    from paddleocr import PaddleOCR, PPStructureV3

    print("\n--- PP-OCRv5 (text detection + recognition) ---")
    ocr = PaddleOCR(
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=False,
        lang="en",
        device=settings.ocr_device,
    )
    ocr_results = ocr.predict(image_path)
    for res in ocr_results:
        texts = res.get("rec_texts", [])
        scores = res.get("rec_scores", [])
        print(f"Detected {len(texts)} text lines.")
        if texts:
            print(f"Sample recognized line: {texts[0]!r} (confidence {scores[0]:.3f})")

    print("\n--- PP-StructureV3 (layout + tables + formulas) ---")
    structure = PPStructureV3(device=settings.layout_device, use_chart_recognition=False)
    structure_results = structure.predict(image_path)
    for res in structure_results:
        blocks = res.get("parsing_res_list", [])
        block_types = [b.get("block_label") for b in blocks]
        print(f"Detected {len(blocks)} layout blocks: {block_types[:15]}")

        table_blocks = [b for b in blocks if b.get("block_label") == "table"]
        if table_blocks:
            html = table_blocks[0].get("block_content", "")
            print(f"Sample table HTML (first 200 chars): {html[:200]!r}")
        else:
            print("No table blocks detected on this page.")

        formula_blocks = [b for b in blocks if b.get("block_label") == "formula"]
        if formula_blocks:
            latex = formula_blocks[0].get("block_content", "")
            print(f"Sample formula LaTeX: {latex!r}")
        else:
            print("No formula blocks detected on this page.")

    print("\nSmoke test complete.")


if __name__ == "__main__":
    main()
