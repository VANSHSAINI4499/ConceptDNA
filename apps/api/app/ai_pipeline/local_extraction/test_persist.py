"""Coverage for persist.py — same MagicMock/no-real-DB style as
app/ai_pipeline/pdf_ingest/test_persistence.py. Uses a real PipelineResult
(produced by running the real pipeline.run() against synthetic embedded_text
PDFs, not a hand-built fake) so persist.py is verified against genuine
upstream output, not a shape I imagined."""

import uuid
from unittest.mock import MagicMock, patch

import fitz
import pytest

from app.ai_pipeline.local_extraction.persist import persist_local_extraction
from app.ai_pipeline.local_extraction.pipeline import run


def _text_pdf(lines: list[str]) -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_textbox(fitz.Rect(50, 50, 545, 792), "\n".join(lines), fontsize=10)
    return doc.tobytes()


@pytest.fixture
def real_pipeline_result():
    question_lines = [
        "1. What is the SI unit of force?",
        "(1)Newton", "(2)Joule", "(3)Watt", "(4)Pascal",
        "2. What is the SI unit of energy?",
        "(1)Newton", "(2)Joule", "(3)Watt", "(4)Pascal",
        "Filler text to ensure this page has a substantial real text layer. " * 3,
    ]
    solution_lines = [
        "(PHYSICS)", "1. (1)", "2. (2)", "Hints & Solutions",
        "1. (1) Newton is the SI unit of force by definition, a standard fact.",
        "2. (2) Joule is the SI unit of energy by definition, a standard fact.",
        "Filler text to ensure this page has a substantial real text layer. " * 3,
    ]
    question_pdf = _text_pdf(question_lines)
    solution_pdf = _text_pdf(solution_lines)
    result = run(question_pdf, solution_pdf, job_id="job-persist-1", expected_max=2)
    return result, question_pdf, solution_pdf


@pytest.fixture
def assertion_reason_pipeline_result():
    """A second, separate fixture (Structured-question-content initiative,
    Phase 2) — the shared `real_pipeline_result` above is deliberately kept
    plain-only so existing tests pinned to it stay unaffected. This one adds
    a real assertion/reason-shaped question so question_type detection is
    verified through the REAL local pipeline (OCR/segmentation included),
    not just the question_structure unit tests."""
    question_lines = [
        "1. What is the SI unit of force?",
        "(1)Newton", "(2)Joule", "(3)Watt", "(4)Pascal",
        "2. Given below are two statements: one is labelled as Assertion A "
        "and the other is labelled as Reason R: Assertion A: Newton's laws "
        "describe the motion of a body. Reason R: Force equals mass times "
        "acceleration. In the light of the above statements, choose the "
        "correct answer from the options given below.",
        "(1)Both A and R are true", "(2)A is true but R is false",
        "(3)A is false but R is true", "(4)Both A and R are false",
        "Filler text to ensure this page has a substantial real text layer. " * 3,
    ]
    solution_lines = [
        "(PHYSICS)", "1. (1)", "2. (1)", "Hints & Solutions",
        "1. (1) Newton is the SI unit of force by definition, a standard fact.",
        "2. (1) Both statements are established physical facts, a standard result.",
        "Filler text to ensure this page has a substantial real text layer. " * 3,
    ]
    question_pdf = _text_pdf(question_lines)
    solution_pdf = _text_pdf(solution_lines)
    result = run(question_pdf, solution_pdf, job_id="job-persist-structure-1", expected_max=2)
    return result, question_pdf, solution_pdf


@patch("app.ai_pipeline.local_extraction.persist.storage.put_bytes")
def test_question_type_and_structured_content_detected_through_real_pipeline(
    mock_put_bytes, assertion_reason_pipeline_result
):
    result, q_pdf, s_pdf = assertion_reason_pipeline_result
    db = _mock_db()

    persist_local_extraction(
        db, result, question_file_name="q.pdf", question_file_bytes=q_pdf,
        solution_file_name="s.pdf", solution_file_bytes=s_pdf,
        uploaded_by=uuid.uuid4(), admin_selected_standard="11th",
    )

    from app.questions.models import Question

    questions = {q.question_number: q for q in (c.args[0] for c in db.add.call_args_list) if isinstance(q, Question)}
    assert questions[1].question_type == "single_correct"
    assert questions[1].structured_content is None

    assert questions[2].question_type == "assertion_reason"
    assert questions[2].structured_content is not None
    assert set(questions[2].structured_content.keys()) == {"assertion", "reason"}
    assert "Newton's laws" in questions[2].structured_content["assertion"]
    assert "Force equals mass" in questions[2].structured_content["reason"]


def _mock_db():
    from unittest.mock import MagicMock

    db = MagicMock()
    # check_duplicate_source_documents's real query — "no duplicate exists
    # yet" for a MagicMock session has to be stubbed explicitly, or `.all()`
    # returns a non-iterable MagicMock and the real function raises.
    db.query.return_value.filter.return_value.all.return_value = []
    return db


@patch("app.ai_pipeline.local_extraction.persist.storage.put_bytes")
def test_persists_both_real_questions_with_stable_ids(mock_put_bytes, real_pipeline_result):
    result, q_pdf, s_pdf = real_pipeline_result
    db = _mock_db()

    persisted = persist_local_extraction(
        db, result, question_file_name="q.pdf", question_file_bytes=q_pdf,
        solution_file_name="s.pdf", solution_file_bytes=s_pdf,
        uploaded_by=uuid.uuid4(), admin_selected_standard="11th",
    )

    assert set(persisted.question_ids.keys()) == {1, 2}
    assert len(set(persisted.question_ids.values())) == 2
    assert persisted.skipped_question_numbers == []
    assert db.commit.called


@patch("app.ai_pipeline.local_extraction.persist.storage.put_bytes")
def test_every_persisted_question_is_pending_review(mock_put_bytes, real_pipeline_result):
    result, q_pdf, s_pdf = real_pipeline_result
    db = _mock_db()

    persist_local_extraction(
        db, result, question_file_name="q.pdf", question_file_bytes=q_pdf,
        solution_file_name="s.pdf", solution_file_bytes=s_pdf,
        uploaded_by=uuid.uuid4(), admin_selected_standard="11th",
    )

    from app.questions.models import Question

    questions = [c.args[0] for c in db.add.call_args_list if isinstance(c.args[0], Question)]
    assert len(questions) == 2
    assert all(q.status == "pending_review" for q in questions)


@patch("app.ai_pipeline.local_extraction.persist.storage.put_bytes")
def test_question_type_is_a_real_valid_enum_value(mock_put_bytes, real_pipeline_result):
    # Real bug caught only by a real DB (a MagicMock session accepts any
    # string silently) — verified independently here against the actual
    # QUESTION_TYPES enum rather than trusting a mock not to catch it again.
    result, q_pdf, s_pdf = real_pipeline_result
    db = _mock_db()

    persist_local_extraction(
        db, result, question_file_name="q.pdf", question_file_bytes=q_pdf,
        solution_file_name="s.pdf", solution_file_bytes=s_pdf,
        uploaded_by=uuid.uuid4(), admin_selected_standard="11th",
    )

    from app.questions.models import QUESTION_TYPES, Question

    questions = [c.args[0] for c in db.add.call_args_list if isinstance(c.args[0], Question)]
    assert all(q.question_type in QUESTION_TYPES for q in questions)


@patch("app.ai_pipeline.local_extraction.persist.storage.put_bytes")
def test_correct_option_is_marked_from_the_real_answer_key(mock_put_bytes, real_pipeline_result):
    result, q_pdf, s_pdf = real_pipeline_result
    db = _mock_db()

    persist_local_extraction(
        db, result, question_file_name="q.pdf", question_file_bytes=q_pdf,
        solution_file_name="s.pdf", solution_file_bytes=s_pdf,
        uploaded_by=uuid.uuid4(), admin_selected_standard="11th",
    )

    from app.questions.models import Option

    options = [c.args[0] for c in db.add.call_args_list if isinstance(c.args[0], Option)]
    # Question 1's answer key says option "1" (Newton); question 2's says "2" (Joule).
    correct = [o for o in options if o.is_correct]
    assert len(correct) == 2
    assert {o.content for o in correct} == {"Newton", "Joule"}


@patch("app.ai_pipeline.local_extraction.persist.storage.put_bytes")
def test_explanation_is_persisted_where_the_student_read_path_expects_it(mock_put_bytes, real_pipeline_result):
    result, q_pdf, s_pdf = real_pipeline_result
    db = _mock_db()

    persist_local_extraction(
        db, result, question_file_name="q.pdf", question_file_bytes=q_pdf,
        solution_file_name="s.pdf", solution_file_bytes=s_pdf,
        uploaded_by=uuid.uuid4(), admin_selected_standard="11th",
    )

    from app.questions.models import Question

    questions = {q.question_number: q for q in (c.args[0] for c in db.add.call_args_list) if isinstance(q, Question)}
    assert "Newton is the SI unit of force" in questions[1].extra["answer_key"]["explanation"]


@patch("app.ai_pipeline.local_extraction.persist.storage.put_bytes")
def test_chapter_and_difficulty_predictions_are_persisted_on_the_question(mock_put_bytes, real_pipeline_result):
    """Real bug found via Phase 15's live verification: chapter/difficulty
    were computed nowhere in the live pipeline before, so these two columns
    were always NULL for every local-engine question regardless of what
    pipeline.run() actually predicted. Mutating the real pipeline result's
    prediction dicts directly (rather than mocking the classifiers) keeps
    this test focused on persist.py's own wiring, which doesn't care how
    the predictions were produced — only that it reads them correctly."""
    result, q_pdf, s_pdf = real_pipeline_result
    result.chapter_predictions = {1: "Units and Measurements", 2: "Work, Energy and Power"}
    result.difficulty_predictions = {1: "easy", 2: "medium"}
    result.chapter_confidence = {1: 0.81, 2: 0.77}
    result.difficulty_confidence = {1: 0.66, 2: 0.71}
    db = _mock_db()

    persist_local_extraction(
        db, result, question_file_name="q.pdf", question_file_bytes=q_pdf,
        solution_file_name="s.pdf", solution_file_bytes=s_pdf,
        uploaded_by=uuid.uuid4(), admin_selected_standard="11th",
    )

    from app.questions.models import Question

    questions = {
        q.question_number: q
        for q in (c.args[0] for c in db.add.call_args_list)
        if isinstance(q, Question)
    }
    assert questions[1].chapter == "Units and Measurements"
    assert questions[2].chapter == "Work, Energy and Power"
    assert questions[1].difficulty == "easy"
    assert questions[2].difficulty == "medium"
    assert questions[1].extra["local_extraction"]["chapter_confidence"] == 0.81
    assert questions[1].extra["local_extraction"]["difficulty_confidence"] == 0.66


@patch("app.ai_pipeline.local_extraction.persist.storage.put_bytes")
def test_chapter_and_difficulty_stay_none_when_the_pipeline_predicted_nothing(mock_put_bytes, real_pipeline_result):
    """The honest default — no trained chapter model exists yet in this
    real dev environment (see docs/EXTRACTION_BUILD_LOG.md Phase 8/15), so
    the real, unmocked pipeline run this fixture produces never predicts a
    chapter; persist.py must not invent one."""
    result, q_pdf, s_pdf = real_pipeline_result
    db = _mock_db()

    persist_local_extraction(
        db, result, question_file_name="q.pdf", question_file_bytes=q_pdf,
        solution_file_name="s.pdf", solution_file_bytes=s_pdf,
        uploaded_by=uuid.uuid4(), admin_selected_standard="11th",
    )

    from app.questions.models import Question

    questions = [c.args[0] for c in db.add.call_args_list if isinstance(c.args[0], Question)]
    assert all(q.chapter is None for q in questions)


@patch("app.ai_pipeline.local_extraction.persist.storage.put_bytes")
def test_local_extraction_metadata_is_recorded_in_extra(mock_put_bytes, real_pipeline_result):
    result, q_pdf, s_pdf = real_pipeline_result
    db = _mock_db()

    persist_local_extraction(
        db, result, question_file_name="q.pdf", question_file_bytes=q_pdf,
        solution_file_name="s.pdf", solution_file_bytes=s_pdf,
        uploaded_by=uuid.uuid4(), admin_selected_standard="11th",
    )

    from app.questions.models import Question

    questions = [c.args[0] for c in db.add.call_args_list if isinstance(c.args[0], Question)]
    for q in questions:
        assert "local_extraction" in q.extra
        assert q.extra["local_extraction"]["pipeline_version"] == "local_extraction-v1"
        assert q.extraction_model == "local"


@patch("app.ai_pipeline.local_extraction.persist.storage.put_bytes")
def test_uploads_source_pdfs_and_page_images_once(mock_put_bytes, real_pipeline_result):
    result, q_pdf, s_pdf = real_pipeline_result
    db = _mock_db()

    persist_local_extraction(
        db, result, question_file_name="q.pdf", question_file_bytes=q_pdf,
        solution_file_name="s.pdf", solution_file_bytes=s_pdf,
        uploaded_by=uuid.uuid4(), admin_selected_standard="11th",
    )

    uploaded_keys = [c.args[0] for c in mock_put_bytes.call_args_list]
    pdf_keys = [k for k in uploaded_keys if k.endswith("original.pdf")]
    page_keys = [k for k in uploaded_keys if "/pages/" in k]
    assert len(pdf_keys) == 2
    assert len(page_keys) == len(set(page_keys))


@patch("app.ai_pipeline.local_extraction.persist.storage.presigned_url", side_effect=lambda key, **k: f"https://cdn/{key}")
@patch("app.ai_pipeline.local_extraction.persist.storage.put_bytes")
def test_formulas_tables_and_diagrams_are_serialized_into_extra(mock_put_bytes, mock_presigned, real_pipeline_result):
    """Uses a hand-built PipelineResult with a formula/table/image
    attached to question 1 (Phase 6's real association logic, not exercised
    by the embedded_text fixture, which never produces media blocks) —
    this isolates persist.py's own serialization of the Phase 5/6 output."""
    from app.ai_pipeline.local_extraction.ir import FormulaBlock, ImageBlock, TableBlock

    result, q_pdf, s_pdf = real_pipeline_result
    q1 = next(v.question for v in result.validation.questions if v.question.question_number == 1)
    q1.formulas.append(FormulaBlock(id="f1", page=1, bbox=(0, 0, 5, 5), reading_order=1, confidence=0.9, latex=r"x=\frac{1}{2}"))
    q1.tables.append(TableBlock(
        id="t1", page=1, bbox=(0, 0, 50, 20), reading_order=2, confidence=0.8,
        rows=[["A", "B"]], html="<table><tr><td>A</td><td>B</td></tr></table>", n_rows=1, n_cols=2,
    ))
    q1.images.append(ImageBlock(id="i1", page=1, bbox=(0, 0, 30, 30), reading_order=3, confidence=1.0, asset_ref="local-extraction/job/pages/p0001/i1.png", ocr_text="Fig. 1"))

    db = _mock_db()
    persist_local_extraction(
        db, result, question_file_name="q.pdf", question_file_bytes=q_pdf,
        solution_file_name="s.pdf", solution_file_bytes=s_pdf,
        uploaded_by=uuid.uuid4(), admin_selected_standard="11th",
    )

    from app.questions.models import Question

    questions = {q.question_number: q for q in (c.args[0] for c in db.add.call_args_list) if isinstance(q, Question)}
    le = questions[1].extra["local_extraction"]
    assert le["formulas"] == [{"latex": r"x=\frac{1}{2}"}]
    assert le["tables"][0]["html"] == "<table><tr><td>A</td><td>B</td></tr></table>"
    assert le["diagrams"][0]["ocr_text"] == "Fig. 1"
    assert le["diagrams"][0]["asset_url"] == "https://cdn/local-extraction/job/pages/p0001/i1.png"
    assert questions[1].extra["has_figure"] is True
    assert questions[2].extra["has_figure"] is False


# Real bug found running app/ml/benchmark.py against the real sample paper a
# second time — no duplicate-source-document check existed here at all.


@patch("app.ai_pipeline.local_extraction.persist.storage.put_bytes")
def test_rejects_a_genuine_duplicate_upload_for_a_different_paper(mock_put_bytes, real_pipeline_result):
    from app.ai_pipeline.local_extraction.persist import DuplicateSourceDocumentError

    result, q_pdf, s_pdf = real_pipeline_result
    db = _mock_db()
    matched_doc = MagicMock(id=uuid.uuid4(), file_hash=_sha256_hex(q_pdf))
    db.query.return_value.filter.return_value.all.return_value = [matched_doc]

    with pytest.raises(DuplicateSourceDocumentError):
        persist_local_extraction(
            db, result, question_file_name="q.pdf", question_file_bytes=q_pdf,
            solution_file_name="s.pdf", solution_file_bytes=s_pdf,
            uploaded_by=uuid.uuid4(), admin_selected_standard="11th",
        )


@patch("app.ai_pipeline.local_extraction.persist.storage.put_bytes")
def test_reuses_the_existing_source_document_when_retrying_the_same_paper(mock_put_bytes, real_pipeline_result):
    """A retry (Phase 12) legitimately re-persists the exact same bytes for
    the exact same TestPaper — that's a reuse, not a rejection, and must not
    re-upload the PDF to storage a second time."""
    result, q_pdf, s_pdf = real_pipeline_result
    db = _mock_db()

    existing_test_paper_id = uuid.uuid4()
    existing_q_doc = MagicMock(id=uuid.uuid4(), file_hash=_sha256_hex(q_pdf))

    # persist_local_extraction's duplicate-handling makes exactly 2 db.query
    # calls in a fixed, known order (only the question hash matches here) before
    # falling through to its normal (already-covered-elsewhere) TestPaper/
    # Question persistence: (1) the combined question+solution file_hash
    # lookup, (2) confirming the matched document belongs to
    # existing_test_paper_id. Sequencing by call order is simpler and more
    # robust here than introspecting SQLAlchemy's InstrumentedAttribute vs.
    # mapped-class argument shapes through a MagicMock.
    query_results = [
        MagicMock(**{"filter.return_value.all.return_value": [existing_q_doc]}),
        MagicMock(**{"filter.return_value.first.return_value": MagicMock()}),  # a real match -> belongs to this paper
    ]
    db.query.side_effect = [*query_results, db.query.return_value]

    persist_local_extraction(
        db, result, question_file_name="q.pdf", question_file_bytes=q_pdf,
        solution_file_name="s.pdf", solution_file_bytes=s_pdf,
        uploaded_by=uuid.uuid4(), admin_selected_standard="11th",
        existing_test_paper_id=existing_test_paper_id,
    )

    # The existing document's bytes are never re-uploaded to storage.
    uploaded_keys = [c.args[0] for c in mock_put_bytes.call_args_list]
    assert not any(k.startswith(f"source_documents/{existing_q_doc.id}/original.pdf") for k in uploaded_keys)


@patch("app.ai_pipeline.local_extraction.persist.storage.put_bytes")
def test_reuses_both_existing_source_documents_on_a_second_retry(mock_put_bytes, real_pipeline_result):
    """Real bug found via Phase 15's live end-to-end verification, NOT by any
    prior unit test: retrying the SAME paper a SECOND time means BOTH the
    question and solution documents already exist simultaneously (the first
    retry already reused/created both). The pre-fix code delegated to
    check_duplicate_source_documents, a deliberate "first match wins" helper
    — fine for its own reject-409 pre-check, wrong here, since it silently
    dropped the second match and crashed trying to re-INSERT an
    already-existing SourceDocument row on the DB's own unique index."""
    result, q_pdf, s_pdf = real_pipeline_result
    db = _mock_db()

    existing_test_paper_id = uuid.uuid4()
    existing_q_doc = MagicMock(id=uuid.uuid4(), file_hash=_sha256_hex(q_pdf))
    existing_s_doc = MagicMock(id=uuid.uuid4(), file_hash=_sha256_hex(s_pdf))

    query_results = [
        MagicMock(**{"filter.return_value.all.return_value": [existing_q_doc, existing_s_doc]}),
        MagicMock(**{"filter.return_value.first.return_value": MagicMock()}),  # question ownership check -> belongs
        MagicMock(**{"filter.return_value.first.return_value": MagicMock()}),  # solution ownership check -> belongs
    ]
    db.query.side_effect = [*query_results, db.query.return_value]

    persist_local_extraction(
        db, result, question_file_name="q.pdf", question_file_bytes=q_pdf,
        solution_file_name="s.pdf", solution_file_bytes=s_pdf,
        uploaded_by=uuid.uuid4(), admin_selected_standard="11th",
        existing_test_paper_id=existing_test_paper_id,
    )

    uploaded_keys = [c.args[0] for c in mock_put_bytes.call_args_list]
    assert not any(k.startswith(f"source_documents/{existing_q_doc.id}/original.pdf") for k in uploaded_keys)
    assert not any(k.startswith(f"source_documents/{existing_s_doc.id}/original.pdf") for k in uploaded_keys)


def _sha256_hex(data: bytes) -> str:
    import hashlib

    return hashlib.sha256(data).hexdigest()
