"""LOCAL_EXTRACTION_PIPELINE.md Phase 10 — persistence. Reuses
`app/ai_pipeline/pdf_ingest/persistence.py`'s exact column-mapping
conventions (same `Question`/`Option` fields, same
`extra["answer_key"]["explanation"]` key the student result page and
mistake book already read — app/tests/router.py — so no read-path change is
needed) rather than inventing a second schema. The one new key is
`extra["local_extraction"]`, parallel to that module's own
`extra["pdf_ingest"]` — same idea (pipeline version, review flag, reasons),
different pipeline.

Every persisted question gets `status="pending_review"` **unconditionally**
— matching `pdf_ingest.persistence`'s own explicit rule: no confidence score
is high enough to skip admin approval. `validator.py`'s "flagged" vs.
"validated" distinction is real but lives in `extra["local_extraction"]`,
not in the `Question.status` lifecycle column — those are different axes
(admin review state vs. this pipeline's own quality signal).

`subject`/`chapter`/`difficulty` all come from `pipeline.py`'s real,
trained local classifiers (`app/ml/classifiers/`, wired in after Phase 15's
live verification) — `chapter`/`difficulty` were previously computed
nowhere in the live pipeline and always persisted as NULL; they are real
per-question predictions now, honestly `None` only when no trained model
was loadable or the classifier itself abstained (confidence below
`classification_min_confidence`), never a guess.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.ai_pipeline.local_extraction.pipeline import PipelineResult
from app.ai_pipeline.local_extraction.text_normalizer import normalize_text
from app.ai_pipeline.pdf_ingest.persistence import DuplicateSourceDocumentError
from app.ai_pipeline.question_structure import classify_and_extract
from app.ai_pipeline.renderer import render_page
from app.core import storage
from app.questions.models import Option, Question
from app.questions.source_document_models import SourceDocument, TestPaper

PIPELINE_VERSION = "local_extraction-v1"


@dataclass(frozen=True)
class PersistedLocalExtractionResult:
    question_document_id: uuid.UUID
    solution_document_id: uuid.UUID
    test_paper_id: uuid.UUID
    question_ids: dict[int, uuid.UUID]
    skipped_question_numbers: list[int]


def _sha256(data: bytes) -> str:
    import hashlib

    return hashlib.sha256(data).hexdigest()


def persist_local_extraction(
    db: Session,
    result: PipelineResult,
    *,
    question_file_name: str,
    question_file_bytes: bytes,
    solution_file_name: str,
    solution_file_bytes: bytes,
    uploaded_by: uuid.UUID,
    admin_selected_standard: str,
    existing_test_paper_id: uuid.UUID | None = None,
) -> PersistedLocalExtractionResult:
    q_hash = _sha256(question_file_bytes)
    s_hash = _sha256(solution_file_bytes)

    # Real bug found running this module's own benchmark (app/ml/benchmark.py)
    # against the real sample paper a second time: no duplicate check existed
    # here at all (unlike the reused pdf_ingest.persistence path), so a
    # second persist of the same real file crashed on the DB's own unique
    # index instead of failing cleanly. A retry (Phase 12) legitimately
    # re-persists the SAME bytes for the SAME TestPaper, so a match against
    # that specific paper is a reuse, not a rejection; a match against any
    # OTHER paper still raises.
    #
    # Real bug #2, found via Phase 15's live end-to-end verification (not by
    # any unit test): pdf_ingest.persistence.check_duplicate_source_documents
    # is deliberately a "first match wins" helper — fine for its own
    # reject-409 pre-check, which only needs to know a duplicate exists at
    # all, not which one. But retrying the SAME paper a second time means
    # BOTH the question and solution documents already exist simultaneously
    # — "first match wins" silently ignored the second one, leaving
    # existing_s_doc unset and crashing on the DB's own unique index when
    # this function tried to INSERT a second row for an already-existing
    # solution document hash. Fixed by resolving both hashes independently
    # in one query, not by delegating to that single-match helper.
    existing_docs = {
        doc.file_hash: doc
        for doc in db.query(SourceDocument).filter(SourceDocument.file_hash.in_([q_hash, s_hash])).all()
    }

    def _resolve_existing(file_hash: str, file_name: str) -> SourceDocument | None:
        matched_doc = existing_docs.get(file_hash)
        if matched_doc is None:
            return None
        belongs_to_this_paper = existing_test_paper_id is not None and (
            db.query(TestPaper)
            .filter(
                TestPaper.id == existing_test_paper_id,
                (TestPaper.source_question_document_id == matched_doc.id)
                | (TestPaper.source_solution_document_id == matched_doc.id),
            )
            .first()
            is not None
        )
        if not belongs_to_this_paper:
            raise DuplicateSourceDocumentError(file_hash, file_name)
        return matched_doc

    existing_q_doc = _resolve_existing(q_hash, question_file_name)
    existing_s_doc = _resolve_existing(s_hash, solution_file_name)

    if existing_q_doc is not None:
        q_doc = existing_q_doc
    else:
        q_doc = SourceDocument(
            id=uuid.uuid4(), file_name=question_file_name, file_hash=q_hash,
            document_type="question_paper", source_type="manual_upload", uploaded_by=uploaded_by,
            category_at_ingestion=admin_selected_standard, source_page_count=result.question_document.page_count,
        )
        db.add(q_doc)

    if existing_s_doc is not None:
        s_doc = existing_s_doc
    else:
        s_doc = SourceDocument(
            id=uuid.uuid4(), file_name=solution_file_name, file_hash=s_hash,
            document_type="answer_key_solutions", source_type="manual_upload", uploaded_by=uploaded_by,
            category_at_ingestion=admin_selected_standard, source_page_count=result.solution_document.page_count,
        )
        db.add(s_doc)
    db.flush()

    if existing_q_doc is None:
        storage.put_bytes(f"source_documents/{q_doc.id}/original.pdf", question_file_bytes, "application/pdf")
    if existing_s_doc is None:
        storage.put_bytes(f"source_documents/{s_doc.id}/original.pdf", solution_file_bytes, "application/pdf")

    test_paper_fields = dict(
        test_name=question_file_name.rsplit(".", 1)[0] or "Untitled",
        phase=None, test_date=None, test_code=None, standard=admin_selected_standard,
        source_question_document_id=q_doc.id, source_solution_document_id=s_doc.id,
        ingestion_status="completed" if result.status == "succeeded" else "needs_review",
        validation_status=None, total_questions=len(result.validation.questions),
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

    page_numbers = sorted({v.question.source_pages[0] for v in result.validation.questions if v.question.source_pages})
    page_image_urls: dict[int, str] = {}
    for page_number in page_numbers:
        rendered = render_page(question_file_bytes, page_number, dpi=200)
        key = f"source_documents/{q_doc.id}/pages/page-{page_number:04d}.png"
        storage.put_bytes(key, rendered.png_bytes, "image/png")
        page_image_urls[page_number] = key

    question_ids: dict[int, uuid.UUID] = {}
    skipped: list[int] = []

    for v in result.validation.questions:
        pq = v.question
        if not pq.source_pages:
            skipped.append(pq.question_number)
            continue
        source_page = pq.source_pages[0]
        page_key = page_image_urls.get(source_page)
        if page_key is None:
            skipped.append(pq.question_number)
            continue

        explanation = normalize_text(result.explanations.get(pq.question_number, ""))
        subject = result.subject_predictions.get(pq.question_number)
        chapter = result.chapter_predictions.get(pq.question_number)
        difficulty = result.difficulty_predictions.get(pq.question_number)
        correct_label = result.correct_answers.get(pq.question_number)
        # Collapses OCR/text-layer line-wrap breaks into spaces (real
        # paragraph breaks kept) — applied only here, at persistence, so
        # question_segmenter's own reading-order position matching (which
        # needs the raw, unnormalized text) is unaffected. Structure
        # detection below runs on this SAME normalized text, so
        # structured_content's parts match what's actually stored/displayed.
        normalized_stem = normalize_text(pq.stem) or ""
        has_figure = bool(pq.images)
        question_type, structured_content, structure_reasons = classify_and_extract(normalized_stem, has_figure)

        question = Question(
            id=uuid.uuid4(),
            question_type=question_type,
            subject=subject,
            chapter=chapter,
            difficulty=difficulty,
            standard=admin_selected_standard,
            question_number=pq.question_number,
            stem_text=normalized_stem or None,
            structured_content=structured_content,
            source_page_image_url=page_key,
            status="pending_review",
            confidence_score=v.confidence.overall,
            extraction_confidence=v.confidence.overall,
            classification_confidence=v.confidence.classification_confidence,
            answer_mapping_confidence=v.confidence.mapping_confidence,
            source_document_id=q_doc.id,
            source_page_number=source_page,
            extraction_model="local",
            fingerprint=v.fingerprint or None,
            extra={
                "answer_key": {"explanation": explanation},
                "has_figure": has_figure,
                "local_extraction": {
                    "pipeline_version": PIPELINE_VERSION,
                    "needs_review": v.status == "flagged" or bool(structure_reasons),
                    "errors": [
                        {"type": e.error_type.value, "message": e.message, "severity": e.severity}
                        for e in v.errors
                    ]
                    + [{"type": "structure_detection", "message": r, "severity": "info"} for r in structure_reasons],
                    "is_duplicate": v.is_duplicate,
                    # Chapter/difficulty confidence, kept alongside the
                    # existing subject-only classification_confidence column
                    # (unchanged meaning — validator.py/confidence.py's
                    # overall-confidence composite already reads that column
                    # specifically) rather than touching it, since these two
                    # classifiers were wired in after that contract existed.
                    "chapter_confidence": result.chapter_confidence.get(pq.question_number),
                    "difficulty_confidence": result.difficulty_confidence.get(pq.question_number),
                    "confidence_breakdown": {
                        "text": v.confidence.text_confidence,
                        "option": v.confidence.option_confidence,
                        "layout": v.confidence.layout_confidence,
                        "formula": v.confidence.formula_confidence,
                        "mapping": v.confidence.mapping_confidence,
                        "classification": v.confidence.classification_confidence,
                    },
                    # Rendered by the admin Review Queue/Question Bank
                    # alongside the existing stem/option content — see
                    # docs/EXTRACTION_BUILD_LOG.md Phase 11 for why these are
                    # a separate list rather than spliced into stem_text at
                    # an exact character position (not reliably known from
                    # OCR block metadata).
                    "formulas": [{"latex": f.latex} for f in pq.formulas],
                    "tables": [{"html": t.html, "n_rows": t.n_rows, "n_cols": t.n_cols} for t in pq.tables],
                    "diagrams": [
                        {"asset_url": storage.presigned_url(img.asset_ref), "ocr_text": img.ocr_text}
                        for img in pq.images
                    ],
                },
            },
        )
        db.add(question)
        db.flush()

        for opt in pq.options:
            db.add(
                Option(
                    id=uuid.uuid4(), question_id=question.id, option_type="text",
                    content=normalize_text(opt.text),
                    is_correct=(correct_label is not None and opt.label == correct_label),
                    order_index=opt.order, label=opt.label,
                )
            )
        question_ids[pq.question_number] = question.id

    db.commit()

    return PersistedLocalExtractionResult(
        question_document_id=q_doc.id, solution_document_id=s_doc.id, test_paper_id=test_paper.id,
        question_ids=question_ids, skipped_question_numbers=skipped,
    )
