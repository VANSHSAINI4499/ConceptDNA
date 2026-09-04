"""Integration test against the real MS-01 11th Phase-2 fixture (plan §3),
covering Phase 5 (mapping/subject/standard) on top of Phase 4's extraction."""

from pathlib import Path

import pytest

from app.ai_pipeline.pdf_ingest.mapping import map_extraction
from app.ai_pipeline.pdf_ingest.pipeline import extract

FIXTURE_DIR = Path(__file__).resolve().parents[5] / "tests" / "fixtures" / "sample_papers" / "ms01_11th_phase2"
Q_PDF = FIXTURE_DIR / "MS-01_14-Jun-2026_Weekday_11th_Ph-2_Code_466_Questions.pdf"
A_PDF = FIXTURE_DIR / "MS-01_14-Jun-2026_Weekday_11th_Ph-2_Code_466_Answer Key & Solutions.pdf"

pytestmark = pytest.mark.skipif(
    not (Q_PDF.exists() and A_PDF.exists()), reason="reference fixture PDFs not present in this checkout"
)

# This fixture's own known ranges (plan §3) — passed explicitly by the
# caller, never a module default, per subject_assignment.py's docstring.
FIXTURE_SUBJECT_RANGES = {"Physics": (1, 45), "Chemistry": (46, 90), "Botany": (91, 135), "Zoology": (136, 180)}


@pytest.fixture(scope="module")
def extraction():
    return extract(Q_PDF.read_bytes(), A_PDF.read_bytes())


def test_subject_assignment_matches_expected_45_45_45_45_split(extraction):
    """The plan's §3 expected split — reached via real answer-key header
    detection, not the fixed-range fallback (asserted separately below)."""
    result = map_extraction(
        extraction, admin_selected_standard="11th", subject_fixed_range_fallback=FIXTURE_SUBJECT_RANGES
    )
    counts: dict[str, int] = {}
    for q in result.questions:
        counts[q.subject] = counts.get(q.subject, 0) + 1
    assert counts == {"Physics": 45, "Chemistry": 45, "Botany": 45, "Zoology": 45}


def test_subject_assignment_used_real_headers_not_the_fallback(extraction):
    """The fixed ranges were provided but should be unused on this fixture
    — the answer key's own headers fully cover all 180 questions."""
    result = map_extraction(
        extraction, admin_selected_standard="11th", subject_fixed_range_fallback=FIXTURE_SUBJECT_RANGES
    )
    fallback_used = [q.question_number for q in result.questions if q.subject_source == "fixed_range_fallback"]
    assert fallback_used == []


def test_standard_assignment_from_admin_selection(extraction):
    result = map_extraction(extraction, admin_selected_standard="11th")
    assert result.standard_used == "11th"
    assert result.standard_mismatch is False
    assert all(q.standard == "11th" for q in result.questions)


def test_standard_mismatch_is_flagged_not_silently_resolved(extraction):
    """The document's own text says '11th NEET' — selecting '12th' at
    upload must be caught, not silently trusted from either side."""
    result = map_extraction(extraction, admin_selected_standard="12th")
    assert result.standard_mismatch is True
    assert "11th" in result.standard_mismatch_reason
    assert "12th" in result.standard_mismatch_reason
    # still uses the admin's selection (primary source, plan §7 Phase 5) —
    # the mismatch is reported, not auto-corrected
    assert result.standard_used == "12th"


def test_every_question_has_a_correct_option_marked(extraction):
    """The deterministic join must correctly translate the answer key's
    correct_option into is_correct on the matching MappedOption for every
    one of the 180 questions on this fixture."""
    result = map_extraction(
        extraction, admin_selected_standard="11th", subject_fixed_range_fallback=FIXTURE_SUBJECT_RANGES
    )
    no_correct_marked = [
        q.question_number
        for q in result.questions
        if len(q.options) == 4 and not any(o.is_correct for o in q.options)
    ]
    assert no_correct_marked == []


def test_clean_question_has_full_confidence_and_no_review(extraction):
    result = map_extraction(
        extraction, admin_selected_standard="11th", subject_fixed_range_fallback=FIXTURE_SUBJECT_RANGES
    )
    q1 = next(q for q in result.questions if q.question_number == 1)
    assert q1.needs_review is False
    assert q1.answer_mapping_confidence == 1.0
    assert q1.subject == "Physics"
    assert q1.explanation_text is not None and len(q1.explanation_text) > 0
