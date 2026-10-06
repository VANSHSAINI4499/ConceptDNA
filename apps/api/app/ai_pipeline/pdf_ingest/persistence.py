"""Database persistence (plan §7 Phase 8): "Persist only validated records;
needs_review records persist too, just flagged" / "New question IDs are
stable post-ingestion — nothing downstream should need to re-map them
later."

Real architectural finding, stated rather than silently worked around: the
EXISTING `Question` table (extended, not replaced, per the Phase 1/2
decision) requires `source_page_image_url` NOT NULL — the old vision
pipeline always has one because it renders per-question crops. This new
pipeline has a per-PAGE image (via the existing renderer, reused unchanged)
but no per-question crop. Solution used here: render+store each source page
ONCE and reuse its URL for every question extracted from that page — this
satisfies "preserve source_page reference so the frontend can render the
original" (plan §7 Phase 4) without inventing a fake per-question crop.

The one case this can't honestly satisfy: a question_number with NOTHING
extracted at all (no page, no stem — plan §5 check 6's "unexplained gap").
There's no real page image to point at, so — rather than fabricate a
storage key that resolves to nothing — this function does NOT create a
Question row for it; the gap is still surfaced, at the TestPaper level, via
validation's existing `paper_level_errors` (unchanged from Phase 6). On the
real fixture this never happens (180/180/180 all had a source page), so
this is a documented edge case, not a silent gap in day-to-day use.

Every persisted question gets `status="pending_review"` unconditionally —
Rules.md: never auto-publish, no confidence score is high enough to skip
Admin approval. `verification_status` stays its column default
("unverified") — the independent solver/verifier stage (Memory.md) is a
separate, later concern, untouched here.
"""

import hashlib
import logging
import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session, selectinload

from app.ai_pipeline.local_extraction.text_normalizer import normalize_text
from app.ai_pipeline.pdf_ingest.figures import find_question_figures, render_figure
from app.ai_pipeline.pdf_ingest.fingerprint import compute_fingerprint
from app.ai_pipeline.pdf_ingest.ingest import IngestionRunResult
from app.ai_pipeline.pdf_ingest.mapping import MappedQuestion
from app.ai_pipeline.question_structure import classify_and_extract
from app.ai_pipeline.renderer import render_page
from app.core import storage
from app.questions.models import Option, Question
from app.questions.source_document_models import SourceDocument, TestPaper

logger = logging.getLogger(__name__)

def _store_question_figures(question_file_bytes: bytes, document_id: uuid.UUID, run_result: IngestionRunResult) -> dict[int, str]:
    """Detects each question's figure (figures.py), renders it, stores it,
    and returns {question_number: storage key}. A failure here must never
    fail the upload — questions are still usable without their figure, and
    the admin can still see the full page."""
    questions_by_page: dict[int, set[int]] = {}
    for mq in run_result.mapping.questions:
        if mq.source_page:
            questions_by_page.setdefault(mq.source_page, set()).add(mq.question_number)
    try:
        figures = find_question_figures(question_file_bytes, questions_by_page)
    except Exception:
        logger.exception("figure detection failed for document %s", document_id)
        return {}
    keys: dict[int, str] = {}
    for figure in figures:
        try:
            key = f"source_documents/{document_id}/figures/q-{figure.question_number:03d}.png"
            storage.put_bytes(key, render_figure(question_file_bytes, figure), "image/png")
            keys[figure.question_number] = key
        except Exception:
            logger.exception("figure render/upload failed for document %s question %s", document_id, figure.question_number)
    return keys


class DuplicateSourceDocumentError(Exception):
    """A file with this exact content (file_hash) already exists — reject,
    per the reject-409 idempotency strategy (Phase 1/2 decision #3). The
    unique index on source_documents.file_hash (migration 0028) would also
    catch this at the DB level, but checking first avoids a half-finished
    storage upload before the DB tells us."""

    def __init__(self, file_hash: str, filename: str):
        self.file_hash = file_hash
        self.filename = filename
        super().__init__(f"a source document with this exact content already exists (uploaded as {filename!r})")


@dataclass(frozen=True)
class PersistedIngestionResult:
    source_document_ids: dict[str, uuid.UUID]  # "question_paper" | "answer_key_solutions" -> id
    test_paper_id: uuid.UUID
    question_ids: dict[int, uuid.UUID]  # question_number -> new Question.id, stable post-ingestion
    skipped_question_numbers: list[int]  # completely-unextracted numbers — see module docstring


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check_duplicate_source_documents(
    db: Session, question_hash: str, solution_hash: str
) -> tuple[str, str] | None:
    """The one query behind the reject-409 idempotency strategy (Phase 1/2
    decision #3) — extracted so it can run synchronously in the admin
    router BEFORE any TestPaper/job row is created (not just here, deep
    inside the Celery task, which would let a repeat upload create a
    duplicate TestPaper and burn a full pipeline run before ever failing).
    Kept as a call inside persist_ingestion too, unchanged, as the
    concurrent-upload safety net a synchronous pre-check alone can't cover
    (two uploads of the same file, both passing the pre-check before either
    commits) — same defense-in-depth relationship as this codebase's
    unique DB index existing even where an application check also runs.

    Returns (matched_hash, "question" | "solution") for the first match
    found, or None if neither hash exists yet.
    """
    existing = (
        db.query(SourceDocument.file_hash)
        .filter(SourceDocument.file_hash.in_([question_hash, solution_hash]))
        .all()
    )
    existing_hashes = {row[0] for row in existing}
    if question_hash in existing_hashes:
        return question_hash, "question"
    if solution_hash in existing_hashes:
        return solution_hash, "solution"
    return None


def load_existing_fingerprints(db: Session) -> frozenset[str]:
    """For Phase 6's cross-batch duplicate check (validate_extraction's
    `existing_fingerprints` param) to mean anything against the real bank,
    the caller must supply the real bank's fingerprints — this is that
    query. Computed with the same normalize+hash function as everything
    else (fingerprint.py), over every non-rejected question."""
    rows = (
        db.query(Question)
        .filter(Question.status != "rejected")
        .options(selectinload(Question.options))  # avoid N+1 across ~1,800 rows
        .all()
    )
    fingerprints = set()
    for q in rows:
        if q.fingerprint:
            fingerprints.add(q.fingerprint)
        elif q.stem_text:
            fingerprints.add(compute_fingerprint(q.stem_text, [o.content for o in q.options]))
    return frozenset(fingerprints)


def persist_ingestion(
    db: Session,
    run_result: IngestionRunResult,
    *,
    question_file_name: str,
    question_file_bytes: bytes,
    solution_file_name: str,
    solution_file_bytes: bytes,
    uploaded_by: uuid.UUID,
    admin_selected_standard: str,
    existing_test_paper_id: uuid.UUID | None = None,
) -> PersistedIngestionResult:
    """`existing_test_paper_id`: the admin endpoint (Phase 10.5) creates a
    TestPaper row eagerly, synchronously, at upload time — before this
    function ever runs — so `GET /admin/question-papers/{id}` has
    something to poll immediately. When set, this function UPDATES that
    row (now that real parsed metadata exists) instead of creating a
    second one. Left `None` (the original Phase 8 behavior, still exactly
    what the existing tests exercise) for any caller that hasn't already
    created a TestPaper of its own.
    """
    if run_result.mapping is None or run_result.extraction is None:
        raise ValueError("cannot persist an ingestion run that failed pairing/extraction")

    q_hash = _sha256(question_file_bytes)
    s_hash = _sha256(solution_file_bytes)
    duplicate = check_duplicate_source_documents(db, q_hash, s_hash)
    if duplicate is not None:
        matched_hash, which = duplicate
        raise DuplicateSourceDocumentError(
            matched_hash, question_file_name if which == "question" else solution_file_name
        )

    q_doc = SourceDocument(
        id=uuid.uuid4(),
        file_name=question_file_name,
        file_hash=q_hash,
        document_type="question_paper",
        source_type="manual_upload",
        uploaded_by=uploaded_by,
        category_at_ingestion=admin_selected_standard,
        source_page_count=run_result.extraction.question_pdf_page_count,
    )
    s_doc = SourceDocument(
        id=uuid.uuid4(),
        file_name=solution_file_name,
        file_hash=s_hash,
        document_type="answer_key_solutions",
        source_type="manual_upload",
        uploaded_by=uploaded_by,
        category_at_ingestion=admin_selected_standard,
        source_page_count=run_result.extraction.solution_pdf_page_count,
    )
    db.add(q_doc)
    db.add(s_doc)
    db.flush()  # need real .id values before building storage keys around them

    storage.put_bytes(f"source_documents/{q_doc.id}/original.pdf", question_file_bytes, "application/pdf")
    storage.put_bytes(f"source_documents/{s_doc.id}/original.pdf", solution_file_bytes, "application/pdf")

    meta = run_result.extraction.metadata
    # meta.test_date_raw is DD/MM/YYYY exactly as printed — real date
    # parsing is deliberately not done here (locale-ambiguous without a
    # confirmed convention; not asked for by the plan's Phase 8 checklist).
    # test_code similarly isn't threaded through yet — see Known Limitations.
    test_paper_fields = dict(
        test_name=meta.test_name or "Untitled",
        phase=meta.phase,
        test_date=None,
        test_code=None,
        standard=admin_selected_standard,
        source_question_document_id=q_doc.id,
        source_solution_document_id=s_doc.id,
        ingestion_status="completed" if run_result.report.get("success") else "needs_review",
        validation_status=None,
        total_questions=run_result.report.get("total_questions"),
    )
    if existing_test_paper_id is not None:
        test_paper = db.get(TestPaper, existing_test_paper_id)
        if test_paper is None:
            raise ValueError(f"existing_test_paper_id {existing_test_paper_id} does not exist")
        for field, value in test_paper_fields.items():
            setattr(test_paper, field, value)
    else:
        test_paper = TestPaper(id=uuid.uuid4(), **test_paper_fields)
        db.add(test_paper)
    db.flush()

    # Render + upload each unique source page ONCE — reused across every
    # question extracted from that page.
    page_numbers = sorted({q.source_page for q in run_result.mapping.questions if q.source_page})
    page_image_urls: dict[int, str] = {}
    for page_number in page_numbers:
        rendered = render_page(question_file_bytes, page_number, dpi=200)
        key = f"source_documents/{q_doc.id}/pages/page-{page_number:04d}.png"
        storage.put_bytes(key, rendered.png_bytes, "image/png")
        page_image_urls[page_number] = key

    figure_keys = _store_question_figures(question_file_bytes, q_doc.id, run_result)

    # Real bug found via live verification (see Memory.md-style note): an
    # earlier version of this function only recorded Phase 5's
    # mapping-level review_reasons and silently dropped Phase 6's
    # validation-level findings entirely — including duplicate detection.
    # Two real content duplicates against the live bank were persisted with
    # no trace that they were duplicates anywhere in the row. Fixed by
    # merging `run_result.validation`'s per-question outcome (checks
    # failed, is_duplicate, duplicate_of, and its own fingerprint) into the
    # same extra["pdf_ingest"] blob, and treating a question as
    # needs_review if EITHER stage flagged it.
    validation_by_number = (
        {o.question_number: o for o in run_result.validation.outcomes} if run_result.validation else {}
    )

    question_ids: dict[int, uuid.UUID] = {}
    skipped: list[int] = []
    for mq in run_result.mapping.questions:
        if mq.source_page is None:
            # Nothing extracted for this number at all — see module
            # docstring. Surfaced via TestPaper-level validation errors,
            # not a fabricated row here.
            skipped.append(mq.question_number)
            continue

        question, options = build_question_rows(
            mq,
            document_id=q_doc.id,
            page_key=page_image_urls[mq.source_page],
            validation_outcome=validation_by_number.get(mq.question_number),
            figure_key=figure_keys.get(mq.question_number),
        )
        db.add(question)
        db.flush()
        for option in options:
            db.add(option)

        question_ids[mq.question_number] = question.id

    db.commit()

    return PersistedIngestionResult(
        source_document_ids={"question_paper": q_doc.id, "answer_key_solutions": s_doc.id},
        test_paper_id=test_paper.id,
        question_ids=question_ids,
        skipped_question_numbers=skipped,
    )


def build_question_rows(
    mq: MappedQuestion,
    *,
    document_id: uuid.UUID,
    page_key: str,
    validation_outcome,
    figure_key: str | None,
) -> tuple[Question, list[Option]]:
    """One mapped question -> its Question row and Option rows (not yet
    added to a session). Shared by persist_ingestion and the Phase 6 repair
    script (scripts/phase6_repair_live_bank.py), which inserts questions
    the old parser missed — so both write exactly the same row shape."""
    fingerprint = (
        validation_outcome.fingerprint
        if validation_outcome and validation_outcome.fingerprint
        else (compute_fingerprint(mq.stem_text, [o.text for o in mq.options]) if mq.stem_text else None)
    )
    # Collapses the PDF text layer's own line-wrap breaks into spaces
    # (real paragraph breaks kept) — applied after fingerprinting/
    # quality assessment above already ran on the raw text. Structure
    # detection below runs on this SAME normalized text, so
    # structured_content's parts match what's actually stored/displayed
    # in stem_text, never the raw pre-normalization glyphs.
    normalized_stem = normalize_text(mq.stem_text) or ""
    # pdf_ingest has no figure-detection signal of its own (no vision
    # pass) — image_dependent here is detected purely from stem phrasing
    # ("the figure shows...", etc.), same as Phase 0's audit classifier.
    question_type, structured_content, structure_reasons = classify_and_extract(normalized_stem)
    combined_needs_review = (
        mq.needs_review
        or bool(structure_reasons)
        or (validation_outcome.validation_status == "needs_review" if validation_outcome else False)
    )

    question = Question(
        id=uuid.uuid4(),
        question_type=question_type,
        subject=mq.subject,
        standard=mq.standard,
        question_number=mq.question_number,
        stem_text=normalized_stem or None,
        structured_content=structured_content,
        source_page_image_url=page_key,
        status="pending_review",
        confidence_score=mq.answer_mapping_confidence,
        answer_mapping_confidence=mq.answer_mapping_confidence,
        source_document_id=document_id,
        source_page_number=mq.source_page,
        fingerprint=fingerprint,
        extra={
            # 4b-i: persist the worked solution the mapping stage
            # already parsed, verbatim (plan §0: "explanations are
            # preserved verbatim — never summarized, never rewritten").
            # Written to the SAME key the old vision pipeline uses and
            # the student result page / mistake book already read
            # (app/tests/router.py), so no read-path change is needed.
            # A "corrupted" or "empty" explanation is still written
            # here as-is and flagged via explanation_quality — the
            # 4b-ii vision pass replaces the text later, it is never
            # silently dropped now.
            "answer_key": {"explanation": normalize_text(mq.explanation_text or "")},
            "pdf_ingest": {
                "pipeline_version": "pdf_ingest-v1",
                "needs_review": combined_needs_review,
                "mapping_review_reasons": mq.review_reasons + structure_reasons,
                "explanation_quality": mq.explanation_quality,
                "validation_checks_failed": validation_outcome.checks_failed if validation_outcome else [],
                "validation_reasons": validation_outcome.reasons if validation_outcome else [],
                "is_duplicate": validation_outcome.is_duplicate if validation_outcome else False,
                "duplicate_of": validation_outcome.duplicate_of if validation_outcome else None,
                "subject_source": mq.subject_source,
                "content_source": mq.content_source,
            },
            **({"figure_image_key": figure_key} if figure_key else {}),
        },
    )
    options = [
        Option(
            id=uuid.uuid4(),
            question_id=question.id,
            option_type="text",
            content=normalize_text(opt.text),
            is_correct=opt.is_correct,
            order_index=opt.order_index,
            label=str(opt.order_index),
        )
        for opt in mq.options
    ]
    return question, options
