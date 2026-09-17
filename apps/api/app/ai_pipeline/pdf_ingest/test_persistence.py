"""Persistence tests (plan §7 Phase 8). Same MagicMock/no-real-DB style as
app/tests/test_student_security.py and app/bookmarks/test_bookmarks.py —
this project's established convention for service-layer DB tests. Runs the
REAL fixture through the full pipeline first (Phase 7's own machinery) so
the persistence logic is exercised against real, already-validated data,
not synthetic stand-ins — only the DB session and the network-touching
storage.put_bytes call are mocked.
"""

import uuid
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from app.ai_pipeline.pdf_ingest.ingest import UploadedFile, run_ingestion
from app.ai_pipeline.pdf_ingest.persistence import DuplicateSourceDocumentError, persist_ingestion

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
def run_result():
    return run_ingestion(
        UploadedFile(Q_NAME, Q_PDF.read_bytes()),
        UploadedFile(A_NAME, A_PDF.read_bytes()),
        admin_selected_standard="11th",
        subject_fixed_range_fallback=FIXTURE_SUBJECT_RANGES,
    )


def _mock_db_no_existing_hashes():
    db = MagicMock()
    db.query.return_value.filter.return_value.all.return_value = []
    return db


@patch("app.ai_pipeline.pdf_ingest.persistence.storage.put_bytes")
def test_persists_all_180_questions_with_stable_ids(mock_put_bytes, run_result):
    db = _mock_db_no_existing_hashes()
    result = persist_ingestion(
        db,
        run_result,
        question_file_name=Q_NAME,
        question_file_bytes=Q_PDF.read_bytes(),
        solution_file_name=A_NAME,
        solution_file_bytes=A_PDF.read_bytes(),
        uploaded_by=uuid.uuid4(),
        admin_selected_standard="11th",
    )
    assert len(result.question_ids) == 180
    assert result.skipped_question_numbers == []
    assert len(set(result.question_ids.values())) == 180  # every id distinct
    assert db.commit.called


@patch("app.ai_pipeline.pdf_ingest.persistence.storage.put_bytes")
def test_uploads_source_pdfs_and_each_unique_page_once(mock_put_bytes, run_result):
    db = _mock_db_no_existing_hashes()
    persist_ingestion(
        db,
        run_result,
        question_file_name=Q_NAME,
        question_file_bytes=Q_PDF.read_bytes(),
        solution_file_name=A_NAME,
        solution_file_bytes=A_PDF.read_bytes(),
        uploaded_by=uuid.uuid4(),
        admin_selected_standard="11th",
    )
    uploaded_keys = [call.args[0] for call in mock_put_bytes.call_args_list]
    pdf_keys = [k for k in uploaded_keys if k.endswith("original.pdf")]
    page_keys = [k for k in uploaded_keys if "/pages/" in k]
    assert len(pdf_keys) == 2  # question paper + answer key, each uploaded once
    assert len(page_keys) == len(set(page_keys))  # no page ever uploaded twice
    # 180 questions across 16 question-paper pages -> far fewer page uploads than questions
    assert 0 < len(page_keys) < 180


@patch("app.ai_pipeline.pdf_ingest.persistence.storage.put_bytes")
def test_every_question_has_exactly_one_correct_option_persisted(mock_put_bytes, run_result):
    db = _mock_db_no_existing_hashes()
    persist_ingestion(
        db,
        run_result,
        question_file_name=Q_NAME,
        question_file_bytes=Q_PDF.read_bytes(),
        solution_file_name=A_NAME,
        solution_file_bytes=A_PDF.read_bytes(),
        uploaded_by=uuid.uuid4(),
        admin_selected_standard="11th",
    )
    added_options = [call.args[0] for call in db.add.call_args_list if type(call.args[0]).__name__ == "Option"]
    by_question = {}
    for opt in added_options:
        by_question.setdefault(opt.question_id, []).append(opt)
    questions_with_4_options = [qid for qid, opts in by_question.items() if len(opts) == 4]
    for qid in questions_with_4_options:
        correct = [o for o in by_question[qid] if o.is_correct]
        assert len(correct) == 1


@patch("app.ai_pipeline.pdf_ingest.persistence.storage.put_bytes")
def test_every_persisted_question_is_pending_review_never_auto_approved(mock_put_bytes, run_result):
    db = _mock_db_no_existing_hashes()
    persist_ingestion(
        db,
        run_result,
        question_file_name=Q_NAME,
        question_file_bytes=Q_PDF.read_bytes(),
        solution_file_name=A_NAME,
        solution_file_bytes=A_PDF.read_bytes(),
        uploaded_by=uuid.uuid4(),
        admin_selected_standard="11th",
    )
    added_questions = [call.args[0] for call in db.add.call_args_list if type(call.args[0]).__name__ == "Question"]
    assert len(added_questions) == 180
    assert all(q.status == "pending_review" for q in added_questions)


@patch("app.ai_pipeline.pdf_ingest.persistence.storage.put_bytes")
def test_explanation_is_persisted_where_the_student_read_path_expects_it(mock_put_bytes, run_result):
    """4b-i: every persisted question carries its worked solution at
    extra["answer_key"]["explanation"] — the exact key app/tests/router.py
    reads for the student result page and mistake book — plus an
    explanation_quality tag in the pdf_ingest block. Nothing is dropped:
    even a corrupted/empty explanation is written verbatim and flagged."""
    db = _mock_db_no_existing_hashes()
    persist_ingestion(
        db,
        run_result,
        question_file_name=Q_NAME,
        question_file_bytes=Q_PDF.read_bytes(),
        solution_file_name=A_NAME,
        solution_file_bytes=A_PDF.read_bytes(),
        uploaded_by=uuid.uuid4(),
        admin_selected_standard="11th",
    )
    added_questions = [call.args[0] for call in db.add.call_args_list if type(call.args[0]).__name__ == "Question"]
    assert len(added_questions) == 180

    for q in added_questions:
        assert "answer_key" in q.extra and "explanation" in q.extra["answer_key"]
        assert isinstance(q.extra["answer_key"]["explanation"], str)
        assert q.extra["pdf_ingest"]["explanation_quality"] in ("clean", "corrupted", "empty")

    # Pinned to the real fixture result, not smoothed (same convention as
    # test_report.py / test_end_to_end.py): 117 explanations parse clean
    # from the native text layer, 62 are present-but-corrupted, exactly 1
    # (Q134) has no explanation block in the source at all. 179 non-empty.
    non_empty = [q for q in added_questions if q.extra["answer_key"]["explanation"].strip()]
    assert len(non_empty) == 179
    by_quality = {"clean": 0, "corrupted": 0, "empty": 0}
    for q in added_questions:
        by_quality[q.extra["pdf_ingest"]["explanation_quality"]] += 1
    assert by_quality == {"clean": 117, "corrupted": 62, "empty": 1}


@patch("app.ai_pipeline.pdf_ingest.persistence.storage.put_bytes")
def test_question_type_and_structured_content_detected_from_real_stems(mock_put_bytes, run_result):
    """Structured-question-content initiative, Phase 2: question_type is no
    longer hardcoded single_correct (app.ai_pipeline.question_structure
    detects it from the real, already-normalized stem_text), and
    structured_content is populated wherever that detection can be pulled
    apart with full confidence. Pinned to the real fixture result, same
    convention as the explanation-quality test above."""
    db = _mock_db_no_existing_hashes()
    persist_ingestion(
        db,
        run_result,
        question_file_name=Q_NAME,
        question_file_bytes=Q_PDF.read_bytes(),
        solution_file_name=A_NAME,
        solution_file_bytes=A_PDF.read_bytes(),
        uploaded_by=uuid.uuid4(),
        admin_selected_standard="11th",
    )
    added_questions = [call.args[0] for call in db.add.call_args_list if type(call.args[0]).__name__ == "Question"]
    assert len(added_questions) == 180

    by_type: dict[str, int] = {}
    for q in added_questions:
        by_type[q.question_type] = by_type.get(q.question_type, 0) + 1
    assert by_type == {"single_correct": 157, "assertion_reason": 10, "match_following": 6, "statement_pair": 7}

    # Every non-single_correct question on this fixture structures cleanly —
    # no fabricated/partial structure and no missed one on this real paper.
    for q in added_questions:
        if q.question_type == "single_correct":
            assert q.structured_content is None
        else:
            assert q.structured_content, f"Q{q.question_number} ({q.question_type}) missing structured_content"

    match_following = next(q for q in added_questions if q.question_type == "match_following")
    assert set(match_following.structured_content.keys()) == {"list_i", "list_ii"}
    assert set(match_following.structured_content["list_i"].keys()) == {"A", "B", "C", "D"}
    assert set(match_following.structured_content["list_ii"].keys()) == {"I", "II", "III", "IV"}

    assertion_reason = next(q for q in added_questions if q.question_type == "assertion_reason")
    assert set(assertion_reason.structured_content.keys()) == {"assertion", "reason"}

    statement_pair = next(q for q in added_questions if q.question_type == "statement_pair")
    assert list(statement_pair.structured_content.keys()) == ["statements"]
    assert len(statement_pair.structured_content["statements"]) == 2


@patch("app.ai_pipeline.pdf_ingest.persistence.storage.put_bytes")
def test_duplicate_content_is_recorded_on_the_persisted_row(mock_put_bytes):
    """Regression: a real bug found via live verification — an earlier
    version of persist_ingestion only recorded Phase 5's mapping-level
    review_reasons and silently dropped Phase 6's validation-level findings
    (including duplicate detection) entirely. Two real content duplicates
    were persisted against the live bank with no trace anywhere in the row
    that they were duplicates."""
    from app.ai_pipeline.pdf_ingest.fingerprint import compute_fingerprint

    # Force question 1 to look like a duplicate of something already in the
    # bank by injecting its own real fingerprint as "existing".
    probe_run = run_ingestion(
        UploadedFile(Q_NAME, Q_PDF.read_bytes()),
        UploadedFile(A_NAME, A_PDF.read_bytes()),
        admin_selected_standard="11th",
        subject_fixed_range_fallback=FIXTURE_SUBJECT_RANGES,
    )
    q1 = next(q for q in probe_run.mapping.questions if q.question_number == 1)
    q1_fingerprint = compute_fingerprint(q1.stem_text, [o.text for o in q1.options])

    dup_run = run_ingestion(
        UploadedFile(Q_NAME, Q_PDF.read_bytes()),
        UploadedFile(A_NAME, A_PDF.read_bytes()),
        admin_selected_standard="11th",
        subject_fixed_range_fallback=FIXTURE_SUBJECT_RANGES,
        existing_fingerprints=frozenset({q1_fingerprint}),
    )
    assert dup_run.report["duplicates"] == 1  # sanity: Phase 6 actually saw it

    db = _mock_db_no_existing_hashes()
    persist_ingestion(
        db,
        dup_run,
        question_file_name=Q_NAME,
        question_file_bytes=Q_PDF.read_bytes(),
        solution_file_name=A_NAME,
        solution_file_bytes=A_PDF.read_bytes(),
        uploaded_by=uuid.uuid4(),
        admin_selected_standard="11th",
    )
    added_questions = [call.args[0] for call in db.add.call_args_list if type(call.args[0]).__name__ == "Question"]
    q1_row = next(q for q in added_questions if q.question_number == 1)
    assert q1_row.extra["pdf_ingest"]["is_duplicate"] is True
    assert q1_row.extra["pdf_ingest"]["duplicate_of"] == "existing_bank"
    assert q1_row.extra["pdf_ingest"]["needs_review"] is True
    assert 7 in q1_row.extra["pdf_ingest"]["validation_checks_failed"]


@patch("app.ai_pipeline.pdf_ingest.persistence.storage.put_bytes")
def test_duplicate_file_hash_is_rejected_before_any_upload(mock_put_bytes, run_result):
    db = MagicMock()
    q_bytes = Q_PDF.read_bytes()
    import hashlib

    existing_hash = hashlib.sha256(q_bytes).hexdigest()
    db.query.return_value.filter.return_value.all.return_value = [(existing_hash,)]

    with pytest.raises(DuplicateSourceDocumentError):
        persist_ingestion(
            db,
            run_result,
            question_file_name=Q_NAME,
            question_file_bytes=q_bytes,
            solution_file_name=A_NAME,
            solution_file_bytes=A_PDF.read_bytes(),
            uploaded_by=uuid.uuid4(),
            admin_selected_standard="11th",
        )
    mock_put_bytes.assert_not_called()
    db.commit.assert_not_called()
