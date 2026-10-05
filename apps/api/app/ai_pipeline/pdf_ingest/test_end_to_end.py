"""Phase 7 — the permanent end-to-end integration test (plan §7 Phase 7 /
§3). Runs the two real, uploaded reference-fixture PDFs through the full
ingestion pipeline (pairing -> extraction -> mapping -> validation ->
report) via the one orchestration entry point (`run_ingestion`), the same
one a real API endpoint would call.

Asserts the plan's exact §3 checklist: 180 questions, 180 answers mapped,
180 explanations mapped, 45/45/45/45 subject split, 0 unmapped
(answers_mapped/explanations_mapped both equal total_questions), 0
unexpected duplicates — with ONE deliberate, explicit deviation from the
plan's literal example JSON: `needs_review` is asserted as the real,
verified 67 (not the plan's illustrative 0). History, each step a real bug
found live, never smoothed: 45 -> 70 (validation.py's check 9 was only
inspecting question-stem corruption, not solution-side too) -> 67 (the
option-splitter itself had two real bugs, found by manually checking
flagged questions against the actual source PDF — see question_parser.py's
`_find_sequential_option_markers` docstring) -> 66 (fix (a): the last
question's trailing-boilerplate truncation was a permanent false-positive
review reason on Q180 when it left a clean, non-empty option — it no
longer flags that case; the stream-order "out of sequence" reason was
also removed as a non-signal, but netted 0 here because every
sequence-flagged question also carried a real text-quality flag). This
was a decision explicitly confirmed with the user rather than assumed.
The plan's own philosophy (§0: "never a silent guess", §5: "never let a
partially-extracted record look like a success") is exactly why this test
pins the honest number instead of quietly matching the example.
"""

from pathlib import Path

import pytest

from app.ai_pipeline.pdf_ingest.ingest import UploadedFile, run_ingestion

FIXTURE_DIR = Path(__file__).resolve().parents[5] / "tests" / "fixtures" / "sample_papers" / "ms01_11th_phase2"
Q_NAME = "MS-01_14-Jun-2026_Weekday_11th_Ph-2_Code_466_Questions.pdf"
A_NAME = "MS-01_14-Jun-2026_Weekday_11th_Ph-2_Code_466_Answer Key & Solutions.pdf"
Q_PDF = FIXTURE_DIR / Q_NAME
A_PDF = FIXTURE_DIR / A_NAME

pytestmark = pytest.mark.skipif(
    not (Q_PDF.exists() and A_PDF.exists()), reason="reference fixture PDFs not present in this checkout"
)

FIXTURE_SUBJECT_RANGES = {"Physics": (1, 45), "Chemistry": (46, 90), "Botany": (91, 135), "Zoology": (136, 180)}

EXPECTED_REPORT = {
    "success": True,
    "status": "completed",
    "standard": "11th",
    "total_questions": 180,
    "subjects": {"Physics": 45, "Chemistry": 45, "Botany": 45, "Zoology": 45},
    "answers_mapped": 180,
    "explanations_mapped": 180,
    # fix (a) / 4b-i: explanation state, tracked separately from the
    # question's own review status. 117 parse clean from the native text
    # layer and are shippable once persisted; 62 are present but
    # math/glyph-corrupted at source (the real 4b-ii vision-recovery
    # queue); 1 (Q134) has no explanation block in the source PDF at all.
    "explanation_quality": {"clean": 117, "corrupted": 62, "empty": 1},
    "duplicates": 0,
    "needs_review": 66,  # see module docstring — the plan's own example shows 0
    # Ingestion content gate (vision_recovery.py). These tests run without a
    # page reader (no paid API calls), so all 38 corrupted questions are
    # flagged and left for review; in production they are re-read by vision.
    # (All 38 confirmed real corruption by inspection, e.g. Q7's
    # "P = a^3 b^2 / cd" parsed as "3 2\na b\nP\ncd\n=".)
    "content_recovery": {
        "flagged": 38,
        "recovered": 0,
        "unrecovered": 38,
        "pages_read": 0,
        "page_failures": {str(p): "vision recovery not enabled for this run" for p in range(2, 9)},
    },
    # Subject-section titles removed before parsing (section_titles.py) —
    # each previously ended up inside Q45/Q90/Q135's option 4.
    "section_titles_removed": [
        {"page": 2, "text": "Units and Measurements, Mathematical Tools"},
        {"page": 5, "text": "Structure of Atom"},
        {
            "page": 9,
            "text": "Fundamentals of Botany (9th & 10th Class Based Concepts), Cell - The Unit of Life (Part Test)-, "
            "What is a Cell? Discovery of The Cell, Microscopy, Cell Theory, Overview of Cell,",
        },
        {"page": 9, "text": "Types of Cell, Structure Prokaryotic Cell, Prokaryotic Cells, Eukaryotic Cells"},
        {"page": 12, "text": "Structural Organisation in Animals – Tissue only (Part)"},
    ],
}


def _run(file_a: UploadedFile, file_b: UploadedFile):
    return run_ingestion(
        file_a,
        file_b,
        admin_selected_standard="11th",
        subject_fixed_range_fallback=FIXTURE_SUBJECT_RANGES,
        expected_max=180,
    )


def test_full_pipeline_matches_the_plans_expected_report_shape():
    result = _run(
        UploadedFile(Q_NAME, Q_PDF.read_bytes()),
        UploadedFile(A_NAME, A_PDF.read_bytes()),
    )
    assert result.report == EXPECTED_REPORT


def test_full_pipeline_is_robust_to_file_order():
    """Plan §7 Phase 4: pairing must identify which file is which — never
    assume the caller already sorted question paper vs. answer key."""
    result = _run(
        UploadedFile(A_NAME, A_PDF.read_bytes()),
        UploadedFile(Q_NAME, Q_PDF.read_bytes()),
    )
    assert result.report == EXPECTED_REPORT


def test_persisted_records_would_be_asserted_against_real_data_not_just_http_200():
    """Plan §3: 'The test must assert against actual persisted records
    (question count, subject distribution, a sample of question_number ->
    correct_option -> explanation triples), not merely that the endpoint
    returned HTTP 200.' Persistence itself is Phase 8, not built yet — this
    asserts the same triples against the in-memory mapped records, the
    exact data Phase 8 will persist unchanged."""
    result = _run(
        UploadedFile(Q_NAME, Q_PDF.read_bytes()),
        UploadedFile(A_NAME, A_PDF.read_bytes()),
    )
    by_number = {q.question_number: q for q in result.mapping.questions}

    q1 = by_number[1]
    assert q1.stem_text == "The SI unit for luminous intensity is:"
    assert [o.text for o in q1.options] == ["Mole", "Kelvin", "Ampere", "Candela"]
    correct = next(o for o in q1.options if o.is_correct)
    assert correct.order_index == 4  # Candela — matches the real answer key
    assert "candela" in q1.explanation_text.lower()

    q97 = by_number[97]
    assert q97.subject == "Botany"
    assert "cell" in q97.stem_text.lower()
