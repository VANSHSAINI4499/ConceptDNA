"""Integration test against the real MS-01 11th Phase-2 fixture (plan §3),
covering Phase 6 (validation + report) on top of Phases 4/5.

IMPORTANT, and deliberately pinned rather than smoothed over: the real,
live result on this fixture is `needs_review: 67`, not the `0` in the
plan's own §3 example JSON. History of this number, each change a real bug
found live, not a smoothing: 45 (an earlier check 9 only inspected
question-stem corruption, silently ignoring solution-side corruption
mapping.py already caught) -> 70 (check 9 fixed to look at both) -> 67
(the option-splitter itself had two real bugs — a same-line marker-merge
absorbing the next option's marker+text into the current one, and the
last question in the document absorbing the source paper's own trailing
footer/QR-code/helpline boilerplate because nothing bounded it — found by
manually checking flagged questions against the actual source PDF, not by
inspection; fixing both cleared 3 questions' needs_review entirely and
correctly flagged 1 previously-invisible bad one, net -3). The honest
total is 67 questions whose STEM and/or SOLUTION extracted with detectable
corruption (PUA glyphs / fragmented layout) or genuinely unbounded
trailing content — everything else matches the plan's expected shape
exactly (180/45-45-45-45/180/180/0 duplicates, since this specific test
doesn't inject existing-bank fingerprints). Reaching needs_review=0
requires the vision fallback (real Gemini spend) on those 67 — a
deliberate, explicit-cost decision this test does not make on its own.
"""

from pathlib import Path

import fitz
import pytest

from app.ai_pipeline.pdf_ingest.mapping import map_extraction
from app.ai_pipeline.pdf_ingest.pairing import pair_documents
from app.ai_pipeline.pdf_ingest.pipeline import extract
from app.ai_pipeline.pdf_ingest.report import build_report
from app.ai_pipeline.pdf_ingest.validation import validate_extraction

FIXTURE_DIR = Path(__file__).resolve().parents[5] / "tests" / "fixtures" / "sample_papers" / "ms01_11th_phase2"
Q_NAME = "MS-01_14-Jun-2026_Weekday_11th_Ph-2_Code_466_Questions.pdf"
A_NAME = "MS-01_14-Jun-2026_Weekday_11th_Ph-2_Code_466_Answer Key & Solutions.pdf"
Q_PDF = FIXTURE_DIR / Q_NAME
A_PDF = FIXTURE_DIR / A_NAME

pytestmark = pytest.mark.skipif(
    not (Q_PDF.exists() and A_PDF.exists()), reason="reference fixture PDFs not present in this checkout"
)

FIXTURE_SUBJECT_RANGES = {"Physics": (1, 45), "Chemistry": (46, 90), "Botany": (91, 135), "Zoology": (136, 180)}


@pytest.fixture(scope="module")
def report():
    q_bytes = Q_PDF.read_bytes()
    a_bytes = A_PDF.read_bytes()
    with fitz.open(stream=q_bytes, filetype="pdf") as doc:
        q_first_page = doc[0].get_text()
    with fitz.open(stream=a_bytes, filetype="pdf") as doc:
        a_first_page = doc[0].get_text()

    pairing = pair_documents(Q_NAME, q_first_page, A_NAME, a_first_page)
    extraction = extract(q_bytes, a_bytes)
    mapping = map_extraction(
        extraction, admin_selected_standard="11th", subject_fixed_range_fallback=FIXTURE_SUBJECT_RANGES
    )
    validation = validate_extraction(mapping, pairing, expected_max=180)
    return build_report(mapping, validation)


def test_report_matches_plan_shape_except_needs_review(report):
    assert report["success"] is True
    assert report["status"] == "completed"
    assert report["standard"] == "11th"
    assert report["total_questions"] == 180
    assert report["subjects"] == {"Physics": 45, "Chemistry": 45, "Botany": 45, "Zoology": 45}
    assert report["answers_mapped"] == 180
    assert report["explanations_mapped"] == 180
    assert report["duplicates"] == 0
    # fix (a): explanation state is tracked separately from the question's
    # own review status. The three buckets always sum to total_questions.
    eq = report["explanation_quality"]
    assert set(eq) == {"clean", "corrupted", "empty"}
    assert sum(eq.values()) == 180


def test_needs_review_is_honestly_66_not_the_plans_aspirational_zero(report):
    """Pinned deliberately, not smoothed to match §3's example — see this
    file's module docstring for why, including the real bugs this exact
    number caught. 67 -> 66: the Q180 trailing-boilerplate truncation no
    longer raises a review reason when it leaves a clean, non-empty option
    (it was a permanent false positive); the stream-order "out of
    sequence" reason was also dropped as a non-signal but netted 0 here
    (every sequence-flagged question also had a real text-quality flag)."""
    assert report["needs_review"] == 66
