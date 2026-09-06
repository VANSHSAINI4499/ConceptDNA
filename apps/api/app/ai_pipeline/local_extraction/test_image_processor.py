"""Coverage for image_processor.py — storage and OCR are both mocked."""

from unittest.mock import MagicMock

import numpy as np

import app.ai_pipeline.local_extraction.image_processor as image_processor
from app.ai_pipeline.local_extraction.ir import TextBlock


def _blank_image(w=100, h=100):
    return np.zeros((h, w, 3), dtype=np.uint8)


def test_extract_diagram_stores_real_bytes_and_returns_asset_ref(monkeypatch):
    put_bytes = MagicMock(return_value="https://storage.example/local-extraction/job1/pages/p0002/b1.png")
    monkeypatch.setattr(image_processor.storage, "put_bytes", put_bytes)
    monkeypatch.setattr(image_processor, "run_ocr", lambda png, page_number: [])

    block = image_processor.extract_diagram(
        _blank_image(), (10, 10, 40, 40), page_number=2, block_id="b1", job_id="job1",
    )

    assert block.asset_ref == "https://storage.example/local-extraction/job1/pages/p0002/b1.png"
    put_bytes.assert_called_once()
    args, kwargs = put_bytes.call_args
    assert args[0] == "local-extraction/job1/pages/p0002/b1.png"
    assert kwargs.get("content_type") == "image/png"


def test_extract_diagram_attaches_ocr_text_when_present(monkeypatch):
    monkeypatch.setattr(image_processor.storage, "put_bytes", lambda *a, **k: "ref")
    text_block = TextBlock(id="t1", page=2, bbox=(0, 0, 10, 10), type="text", reading_order=0, confidence=0.9, text="Fig. 1")
    monkeypatch.setattr(image_processor, "run_ocr", lambda png, page_number: [text_block])

    block = image_processor.extract_diagram(_blank_image(), (0, 0, 20, 20), page_number=2, block_id="b2", job_id="job1")

    assert block.ocr_text == "Fig. 1"


def test_extract_diagram_ocr_text_is_none_when_no_text_found(monkeypatch):
    monkeypatch.setattr(image_processor.storage, "put_bytes", lambda *a, **k: "ref")
    monkeypatch.setattr(image_processor, "run_ocr", lambda png, page_number: [])

    block = image_processor.extract_diagram(_blank_image(), (0, 0, 20, 20), page_number=1, block_id="b3", job_id="job1")

    assert block.ocr_text is None


def test_extract_diagram_never_fails_when_ocr_raises(monkeypatch):
    monkeypatch.setattr(image_processor.storage, "put_bytes", lambda *a, **k: "ref")

    def _raise(*a, **k):
        raise RuntimeError("ocr crashed")

    monkeypatch.setattr(image_processor, "run_ocr", _raise)

    block = image_processor.extract_diagram(_blank_image(), (0, 0, 20, 20), page_number=1, block_id="b4", job_id="job1")

    assert block.ocr_text is None
    assert block.asset_ref == "ref"
