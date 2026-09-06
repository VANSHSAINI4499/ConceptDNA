"""Coverage for table_processor.py's structure-token-to-rows/HTML build and
error handling — the table-structure model and OCR are both mocked (real
inference needs a real table sample this repo doesn't have yet)."""

from unittest.mock import MagicMock

import numpy as np

import app.ai_pipeline.local_extraction.table_processor as table_processor
from app.ai_pipeline.local_extraction.ir import ExtractionErrorType, TextBlock


def _blank_image(w=200, h=100):
    return np.zeros((h, w, 3), dtype=np.uint8)


def _ocr_block(text, cx, cy):
    return TextBlock(id="t", page=1, bbox=(cx - 5, cy - 5, cx + 5, cy + 5), type="text", reading_order=0, confidence=0.9, text=text)


def test_recognize_table_builds_2x2_rows_and_html(monkeypatch):
    fake_model = MagicMock()
    fake_model.predict.return_value = [{
        "structure": ["<table>", "<tr>", "<td>", "</td>", "<td>", "</td>", "</tr>",
                      "<tr>", "<td>", "</td>", "<td>", "</td>", "</tr>", "</table>"],
        "bbox": [
            [(0, 0), (50, 0), (50, 20), (0, 20)],
            [(50, 0), (100, 0), (100, 20), (50, 20)],
            [(0, 20), (50, 20), (50, 40), (0, 40)],
            [(50, 20), (100, 20), (100, 40), (50, 40)],
        ],
    }]
    monkeypatch.setattr(table_processor, "_get_table_model", lambda: fake_model)
    monkeypatch.setattr(
        table_processor, "run_ocr",
        lambda crop, page_number: [
            _ocr_block("A", 25, 10), _ocr_block("B", 75, 10),
            _ocr_block("C", 25, 30), _ocr_block("D", 75, 30),
        ],
    )

    block, error = table_processor.recognize_table(_blank_image(), (0, 0, 100, 40), page_number=2, block_id="tbl1")

    assert error is None
    assert block is not None
    assert block.n_rows == 2
    assert block.n_cols == 2
    assert block.rows == [["A", "B"], ["C", "D"]]
    assert "<table>" in block.html and "</table>" in block.html


def test_recognize_table_returns_error_when_no_rows_parsed(monkeypatch):
    fake_model = MagicMock()
    fake_model.predict.return_value = [{"structure": ["<table>", "</table>"], "bbox": []}]
    monkeypatch.setattr(table_processor, "_get_table_model", lambda: fake_model)
    monkeypatch.setattr(table_processor, "run_ocr", lambda crop, page_number: [])

    block, error = table_processor.recognize_table(_blank_image(), (0, 0, 100, 40), page_number=1, block_id="tbl2")

    assert block is None
    assert error.error_type == ExtractionErrorType.TABLE_RECOGNITION_FAILED


def test_recognize_table_returns_error_when_model_raises(monkeypatch):
    fake_model = MagicMock()
    fake_model.predict.side_effect = RuntimeError("boom")
    monkeypatch.setattr(table_processor, "_get_table_model", lambda: fake_model)

    block, error = table_processor.recognize_table(_blank_image(), (0, 0, 100, 40), page_number=1, block_id="tbl3")

    assert block is None
    assert "boom" in error.message


def test_nearest_text_picks_closest_block():
    blocks = [_ocr_block("far", 500, 500), _ocr_block("near", 10, 10)]
    result = table_processor._nearest_text((12, 12), blocks)
    assert result == "near"


def test_nearest_text_returns_empty_for_no_blocks():
    assert table_processor._nearest_text((0, 0), []) == ""


def test_recognize_table_escapes_html_in_cell_text(monkeypatch):
    """Real finding: cell text is real OCR output (untrusted input) that
    gets rendered as markup in the admin Review Queue — must be escaped
    before interpolation, not just relied on to "usually be plain text"."""
    fake_model = MagicMock()
    fake_model.predict.return_value = [{
        "structure": ["<table>", "<tr>", "<td>", "</td>", "</tr>", "</table>"],
        "bbox": [[(0, 0), (50, 0), (50, 20), (0, 20)]],
    }]
    monkeypatch.setattr(table_processor, "_get_table_model", lambda: fake_model)
    monkeypatch.setattr(
        table_processor, "run_ocr",
        lambda crop, page_number: [_ocr_block("<script>alert(1)</script>", 25, 10)],
    )

    block, error = table_processor.recognize_table(_blank_image(), (0, 0, 100, 20), page_number=1, block_id="tbl4")

    assert error is None
    assert "<script>" not in block.html
    assert "&lt;script&gt;" in block.html
    # The structured `rows` field is never rendered as HTML — keeps the raw text.
    assert block.rows == [["<script>alert(1)</script>"]]
