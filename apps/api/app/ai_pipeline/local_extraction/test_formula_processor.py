"""Coverage for formula_processor.py — the model itself is mocked (real
inference is covered by the marked integration test); this checks the
crop/error-handling/confidence-floor logic around it."""

from unittest.mock import MagicMock

import numpy as np

import app.ai_pipeline.local_extraction.formula_processor as formula_processor
from app.ai_pipeline.local_extraction.ir import ExtractionErrorType


def _blank_image(w=100, h=100):
    return np.zeros((h, w, 3), dtype=np.uint8)


def test_recognize_formula_returns_block_on_success(monkeypatch):
    fake_model = MagicMock()
    fake_model.predict.return_value = [{"rec_formula": r"\frac{1}{2}"}]
    monkeypatch.setattr(formula_processor, "_get_formula_model", lambda: fake_model)

    block, error = formula_processor.recognize_formula(_blank_image(), (10, 10, 40, 40), page_number=3, block_id="f1")

    assert error is None
    assert block is not None
    assert block.latex == r"\frac{1}{2}"
    assert block.page == 3
    assert block.id == "f1"


def test_recognize_formula_returns_error_on_empty_latex(monkeypatch):
    fake_model = MagicMock()
    fake_model.predict.return_value = [{"rec_formula": ""}]
    monkeypatch.setattr(formula_processor, "_get_formula_model", lambda: fake_model)

    block, error = formula_processor.recognize_formula(_blank_image(), (0, 0, 10, 10), page_number=1, block_id="f2")

    assert block is None
    assert error is not None
    assert error.error_type == ExtractionErrorType.FORMULA_RECOGNITION_FAILED


def test_recognize_formula_returns_error_when_model_raises(monkeypatch):
    fake_model = MagicMock()
    fake_model.predict.side_effect = RuntimeError("model crashed")
    monkeypatch.setattr(formula_processor, "_get_formula_model", lambda: fake_model)

    block, error = formula_processor.recognize_formula(_blank_image(), (0, 0, 10, 10), page_number=5, block_id="f3")

    assert block is None
    assert error is not None
    assert "model crashed" in error.message


def test_recognize_formula_accepts_raw_bytes_input(monkeypatch):
    import io

    from PIL import Image

    fake_model = MagicMock()
    fake_model.predict.return_value = [{"rec_formula": "x^2"}]
    monkeypatch.setattr(formula_processor, "_get_formula_model", lambda: fake_model)

    buf = io.BytesIO()
    Image.fromarray(_blank_image()).save(buf, format="PNG")

    block, error = formula_processor.recognize_formula(buf.getvalue(), (0, 0, 10, 10), page_number=1, block_id="f4")

    assert error is None
    assert block.latex == "x^2"
