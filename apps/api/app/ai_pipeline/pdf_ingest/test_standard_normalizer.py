import pytest

from app.ai_pipeline.pdf_ingest.standard_normalizer import normalize_standard


@pytest.mark.parametrize("raw", ["11", "XI", "Class 11", "11th Standard", "11th"])
def test_eleventh_variants(raw):
    assert normalize_standard(raw) == "11th"


@pytest.mark.parametrize("raw", ["12", "XII", "Class 12", "12th Standard", "12th"])
def test_twelfth_variants(raw):
    assert normalize_standard(raw) == "12th"


@pytest.mark.parametrize("raw", ["Dropper", "Repeater", "Dropper Batch", "dropper"])
def test_dropper_variants(raw):
    assert normalize_standard(raw) == "dropper"


@pytest.mark.parametrize("raw", [None, "", "   ", "Foundation", "9th"])
def test_unresolved_returns_none_never_a_guess(raw):
    assert normalize_standard(raw) is None


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("AITS-05_DROPPER_Set-01 NEET (2025-26)_Date-08-02-2026_Question paper.pdf.pdf", "dropper"),
        ("AITS-05_11th_Set-01 NEET (2025-26)_Date-08-02-2026_Question paper.pdf.pdf", "11th"),
        ("AITS-11_Class-12th_Set-01 NEET (2025-26)_Date-12-04-2026_Question paper.pdf.pdf", "12th"),
        ("MS-02_19-Jul-2026_ROI_Class_Dropper_Ph-3_Code_826_Questions.pdf.pdf", "dropper"),
        ("MS-14_15-Feb-2026_ROI_11th_Ph-2_Code_901_Questions.pdf.pdf", "11th"),
    ],
)
def test_underscore_delimited_filenames_resolve_correctly(raw, expected):
    """Regression: a real bug found live during the Phase 9 backfill run —
    Python's \\b word boundary treats '_' as a word character, so
    \\bdropper\\b never matched '_DROPPER_' at all. These are the actual
    real upload filenames from the live bank that exposed it."""
    assert normalize_standard(raw) == expected
