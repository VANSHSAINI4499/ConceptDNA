"""Integration test against the real MS-01 11th Phase-2 fixture (plan §3).
Not the full Phase 7 acceptance test (this is extraction only — no mapping,
subject/standard assignment, validation gate, or persistence yet), but the
hard invariants pinned here are the real, live-verified numbers from the
Phase 4 build session, not aspirational targets.
"""

from pathlib import Path

import pytest

from app.ai_pipeline.pdf_ingest.pipeline import extract

FIXTURE_DIR = Path(__file__).resolve().parents[5] / "tests" / "fixtures" / "sample_papers" / "ms01_11th_phase2"
Q_PDF = FIXTURE_DIR / "MS-01_14-Jun-2026_Weekday_11th_Ph-2_Code_466_Questions.pdf"
A_PDF = FIXTURE_DIR / "MS-01_14-Jun-2026_Weekday_11th_Ph-2_Code_466_Answer Key & Solutions.pdf"

pytestmark = pytest.mark.skipif(
    not (Q_PDF.exists() and A_PDF.exists()), reason="reference fixture PDFs not present in this checkout"
)


@pytest.fixture(scope="module")
def result():
    return extract(Q_PDF.read_bytes(), A_PDF.read_bytes())


def test_metadata_matches_the_real_paper(result):
    assert result.metadata.max_marks == 720
    assert result.metadata.test_date_raw == "14/06/2026"
    assert result.metadata.duration_minutes == 180
    assert result.metadata.phase == "2"
    assert result.metadata.test_name == "Milestone Test-01"
    assert result.metadata.standard_hint == "11th"
    assert result.metadata.marking_positive == 4
    assert result.metadata.marking_negative == 1


def test_all_180_questions_extracted_with_no_gaps(result):
    numbers = sorted(q.question_number for q in result.questions)
    assert numbers == list(range(1, 181))


def test_all_180_answers_mapped_with_no_gaps_duplicates_or_invalid_options(result):
    numbers = sorted(a.question_number for a in result.answer_key.answers)
    assert numbers == list(range(1, 181))
    assert result.answer_key.duplicate_numbers == []
    assert result.answer_key.invalid_options == []


def test_all_180_solutions_extracted_with_no_gaps(result):
    numbers = sorted(s.question_number for s in result.solutions)
    assert numbers == list(range(1, 181))


def test_answer_key_and_solution_agree_on_every_question(result):
    """The two independently-parsed pieces (ANSWER KEY block vs. each
    solution's own restated option) cross-check with zero disagreement on
    this fixture — a real integrity signal, not a tautology, since each is
    parsed from a structurally different part of the document."""
    ak_by_number = {a.question_number: a.correct_option for a in result.answer_key.answers}
    sol_by_number = {s.question_number: s.restated_option for s in result.solutions}
    mismatches = [n for n in ak_by_number if ak_by_number[n] != sol_by_number.get(n)]
    assert mismatches == []


def test_page1_general_instructions_never_shadow_a_real_question(result):
    """Regression for the anchor-collision bug found in this build:
    questions 1-9 must come from the real question pages, never the cover
    page's numbered instructions list."""
    real_stems = {
        1: "SI unit for luminous intensity",
        8: "vernier",
    }
    by_number = {q.question_number: q for q in result.questions}
    for n, expected_fragment in real_stems.items():
        assert expected_fragment.lower() in by_number[n].stem_text.lower()


def test_clean_questions_are_not_flagged(result):
    """A plain-text question with no embedded math must extract with full
    confidence — the failure mode this whole module exists to avoid is
    flagging everything out of caution."""
    by_number = {q.question_number: q for q in result.questions}
    q1 = by_number[1]
    assert q1.needs_review is False
    assert len(q1.options) == 4
    assert [o.text for o in q1.options] == ["Mole", "Kelvin", "Ampere", "Candela"]


def test_math_heavy_questions_are_honestly_flagged_not_silently_trusted(result):
    """The inverse of the above: a known math-corrupted question (confirmed
    live — an error-bar/exponent question whose native text is genuinely
    garbled) must be flagged, never presented as clean."""
    by_number = {q.question_number: q for q in result.questions}
    q28 = by_number[28]
    assert q28.needs_review is True
    assert q28.text_quality is not None and q28.text_quality.pua_char_count > 0


def test_needs_review_rate_is_bounded_both_directions(result):
    """A sanity ceiling and floor on how much of the fixture gets flagged —
    not a precise pin (the text_quality thresholds may be recalibrated
    later), but a real result far outside this range means something
    structural broke, not that a threshold moved a little."""
    flagged = sum(1 for q in result.questions if q.needs_review)
    assert 20 <= flagged <= 90  # observed 45/180 at build time
