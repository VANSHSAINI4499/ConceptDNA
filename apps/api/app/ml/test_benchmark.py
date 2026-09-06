"""Coverage for benchmark.py's own logic — not the pipeline it measures
(already covered by local_extraction's own test suite). Real, measured
benchmark output is exercised manually (see docs/EXTRACTION_BUILD_LOG.md
Phase 13); this checks the CLI contract stays correct without paying the
cost of a real subprocess (this module's own imports are already heavy —
paddleocr, sklearn — no need to pay that twice)."""

import sys

import pytest

from app.ml.benchmark import _format_seconds, main


def test_format_seconds():
    assert _format_seconds(1.234) == "1.23s"
    assert _format_seconds(0.0) == "0.00s"


def test_persist_without_uploaded_by_exits_with_usage_error(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["benchmark.py", "a.pdf", "b.pdf", "--persist"])
    with pytest.raises(SystemExit) as exc_info:
        main()
    assert exc_info.value.code != 0
