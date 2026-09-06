"""LOCAL_EXTRACTION_PIPELINE.md Phase 10 — orchestration. Composes every
processor built in Phases 3-9 as small, ordered steps — this module's own
job is sequencing and per-page error isolation, never the actual OCR/
layout/formula/table/classification/validation logic itself (that all
lives in the modules it calls). A worker task's job is calling `run()` and
updating job status/progress around it — the model inference itself never
runs inside a synchronous request handler.

Per-page isolation (§10): one bad page records `PAGE_PROCESSING_FAILED` and
processing continues — never a total crash from one page. The caller
decides what "one page failed" means for the job's overall status
(`succeeded` vs `partial`), this module only reports it.
"""

from __future__ import annotations

import time
from collections import Counter
from dataclasses import dataclass, field

from app.ai_pipeline.local_extraction.answer_key_mapper import (
    SolutionPairingError,
    map_answers_and_solutions,
)
from app.ai_pipeline.local_extraction.formula_processor import recognize_formula
from app.ai_pipeline.local_extraction.image_processor import extract_diagram
from app.ai_pipeline.local_extraction.ir import Document, ExtractionError, ExtractionErrorType, Page
from app.ai_pipeline.local_extraction.layout_processor import assign_blocks_to_regions, detect_layout
from app.ai_pipeline.local_extraction.ocr_processor import run_ocr
from app.ai_pipeline.local_extraction.pdf_processor import PdfValidationError, build_document
from app.ai_pipeline.local_extraction.question_segmenter import segment_questions
from app.ai_pipeline.local_extraction.table_processor import recognize_table
from app.ai_pipeline.local_extraction.validator import ValidationSummary, validate_questions
from app.ai_pipeline.renderer import render_page
from app.ml.classifiers.chapter_classifier import ChapterClassifier
from app.ml.classifiers.difficulty_classifier import DifficultyClassifier
from app.ml.classifiers.subject_classifier import SubjectClassifier
from app.ml.features import build_difficulty_features


@dataclass
class PageRunResult:
    page: Page
    ocr_confidence: float
    layout_confidence: float
    failed: bool = False
    # Real wall-clock seconds for each real model/processor call made while
    # handling this one page — {} for an embedded_text page (no model calls
    # made). app/ml/benchmark.py (Phase 13) sums these across pages rather
    # than re-timing anything itself, so the benchmark and the production
    # pipeline can never silently drift apart on what "OCR time" means.
    stage_seconds: dict[str, float] = field(default_factory=dict)


@dataclass
class PipelineResult:
    question_document: Document
    solution_document: Document
    page_results: list[PageRunResult]
    validation: ValidationSummary
    errors: list[ExtractionError] = field(default_factory=list)
    status: str = "succeeded"  # "succeeded" | "partial" | "failed"
    # Real per-question outputs the persistence step needs — kept on the
    # result rather than re-derived, so persist.py never has to guess or
    # leave a field blank when the real value was already computed here.
    correct_answers: dict[int, str] = field(default_factory=dict)
    explanations: dict[int, str] = field(default_factory=dict)
    subject_predictions: dict[int, str] = field(default_factory=dict)
    # Chapter needs a predicted subject first (ChapterClassifier is one
    # model per subject — see app/ml/classifiers/chapter_classifier.py), so
    # a question with no subject_prediction never gets a chapter one either.
    # Difficulty has no such dependency on its own model, but its features
    # include `chapter` (see app/ml/features.py), so it still benefits from
    # running after chapter is known.
    chapter_predictions: dict[int, str] = field(default_factory=dict)
    difficulty_predictions: dict[int, str] = field(default_factory=dict)
    chapter_confidence: dict[int, float] = field(default_factory=dict)
    difficulty_confidence: dict[int, float] = field(default_factory=dict)
    # Real wall-clock seconds for the document-level stages (everything not
    # already broken down per-page in page_results[*].stage_seconds).
    stage_seconds: dict[str, float] = field(default_factory=dict)


def _text_layer_blocks(pdf_bytes: bytes, page: Page) -> list:
    """One TextBlock per real embedded-text line, confidence 1.0 since it's
    the PDF's own text layer, not an OCR guess — so question_segmenter.py's
    single Block-based code path works identically for embedded_text and
    scanned/mixed pages, rather than needing two different reconstruction
    strategies.

    Real bug found via Phase 14's parity diff against the reused text-layer
    parser: an earlier version filtered out blank lines here (`if
    line.strip()`), which silently changed the text's line structure enough
    to make `question_parser.parse_questions`'s anchor-scoring algorithm
    miss 10 of 180 real questions on the real sample paper — the same
    questions the reused parser finds correctly when fed the *unfiltered*
    text layer. Blank lines are real structure the parser's own scoring
    depends on, not noise to clean up.

    A second, related bug in the same diff: PyMuPDF's `get_text()` always
    ends a page's text with a trailing "\n" — `splitlines()` silently drops
    that final empty segment (`"a\nb\n".splitlines() == ["a", "b"]`, one
    line short of round-tripping), so rejoining with "\n".join(...) loses
    exactly one trailing newline per page. Since pages are concatenated
    with **no separator** between them (matching `question_parser.
    parse_questions`'s own combining), that one missing newline runs the
    last line of one page directly into the first line of the next —
    corrupting anchor detection specifically for a question that starts or
    ends at a page boundary. `str.split("\n")` is used instead of
    `splitlines()` here specifically because it's exactly reversible: it
    keeps the trailing empty element a final "\n" produces, so rejoining
    with "\n".join(...) reproduces the original text byte-for-byte."""
    from app.ai_pipeline.local_extraction.ir import TextBlock
    from app.ai_pipeline.renderer import extract_text_layer

    text = extract_text_layer(pdf_bytes, page.page_number)
    lines = text.split("\n")
    return [
        TextBlock(
            id=f"p{page.page_number}-text-{i}", page=page.page_number, bbox=(0.0, float(i), 1.0, float(i + 1)),
            type="text", reading_order=i, confidence=1.0, text=line,
        )
        for i, line in enumerate(lines)
    ]


def _process_page(pdf_bytes: bytes, page: Page, job_id: str) -> PageRunResult:
    """OCR + layout + formula/table/diagram extraction for one page — for an
    embedded_text page, skips OCR/layout model inference (the existing
    pdf_ingest text-layer parser already reads it correctly and OCR would
    just spend real CPU time re-deriving what's already known-good) but
    still populates page.blocks from the real text layer, so
    question_segmenter.py has the same Block-based input for every page
    regardless of source."""
    if page.source == "embedded_text":
        page.blocks = _text_layer_blocks(pdf_bytes, page)
        return PageRunResult(page=page, ocr_confidence=1.0, layout_confidence=1.0)

    stage_seconds: Counter[str] = Counter()

    def _timed(stage: str, fn, *args, **kwargs):
        t0 = time.perf_counter()
        result = fn(*args, **kwargs)
        stage_seconds[stage] += time.perf_counter() - t0
        return result

    rendered = render_page(pdf_bytes, page.page_number, dpi=250)
    image_bytes = rendered.png_bytes

    text_blocks = _timed("ocr", run_ocr, image_bytes, page.page_number)
    regions = _timed("layout", detect_layout, image_bytes, page.page_number)
    merged_blocks = assign_blocks_to_regions(text_blocks, regions)

    final_blocks: list = []
    for block in merged_blocks:
        if block.type == "formula":
            formula_block, error = _timed(
                "formula", recognize_formula, image_bytes, block.bbox, page.page_number, block.id,
            )
            if formula_block is not None:
                final_blocks.append(formula_block)
            else:
                page.errors.append(error)
                final_blocks.append(block)  # keep the raw OCR text as a fallback, never drop the region
        elif block.type == "table":
            table_block, error = _timed(
                "table", recognize_table, image_bytes, block.bbox, page.page_number, block.id,
            )
            if table_block is not None:
                final_blocks.append(table_block)
            else:
                page.errors.append(error)
                final_blocks.append(block)
        elif block.type == "image":
            image_block = _timed(
                "image", extract_diagram, image_bytes, block.bbox,
                page_number=page.page_number, block_id=block.id, job_id=job_id,
            )
            final_blocks.append(image_block)
        else:
            final_blocks.append(block)

    page.blocks = final_blocks
    ocr_confidence = sum(b.confidence for b in text_blocks) / len(text_blocks) if text_blocks else 0.0
    layout_confidence = sum(r.confidence for r in regions) / len(regions) if regions else 0.0
    return PageRunResult(
        page=page, ocr_confidence=ocr_confidence, layout_confidence=layout_confidence,
        stage_seconds=dict(stage_seconds),
    )


def run(
    question_pdf_bytes: bytes,
    solution_pdf_bytes: bytes,
    *,
    job_id: str,
    expected_max: int = 180,
    existing_fingerprints: frozenset[str] = frozenset(),
) -> PipelineResult:
    errors: list[ExtractionError] = []
    doc_stage_seconds: Counter[str] = Counter()

    t0 = time.perf_counter()
    try:
        question_document, _ = build_document(question_pdf_bytes, job_id=job_id, file_ref=f"{job_id}/question.pdf")
        solution_document, _ = build_document(solution_pdf_bytes, job_id=job_id, file_ref=f"{job_id}/solution.pdf")
    except PdfValidationError as exc:
        errors.append(
            ExtractionError(error_type=ExtractionErrorType.PAGE_PROCESSING_FAILED, message=str(exc))
        )
        empty_validation = validate_questions(
            [], correct_answers={}, explanations={}, mapping_errors=[],
            page_ocr_confidence={}, layout_confidence_by_page={},
        )
        return PipelineResult(
            question_document=Document(job_id=job_id, file_ref="invalid", page_count=0),
            solution_document=Document(job_id=job_id, file_ref="invalid", page_count=0),
            page_results=[], validation=empty_validation, errors=errors, status="failed",
        )
    doc_stage_seconds["pdf_processing"] += time.perf_counter() - t0

    page_results: list[PageRunResult] = []
    any_page_failed = False
    for page in question_document.pages:
        try:
            page_results.append(_process_page(question_pdf_bytes, page, job_id))
        except Exception as exc:
            any_page_failed = True
            errors.append(
                ExtractionError(
                    error_type=ExtractionErrorType.PAGE_PROCESSING_FAILED,
                    message=f"Page {page.page_number}: {exc}", page=page.page_number,
                )
            )
            page_results.append(PageRunResult(page=page, ocr_confidence=0.0, layout_confidence=0.0, failed=True))

    for page in solution_document.pages:
        # Unconditional, matching the question-document loop above —
        # _process_page itself already skips OCR/layout model inference for
        # an embedded_text page (populating page.blocks cheaply from the
        # real text layer instead), so guarding the call here would only
        # ever break the common embedded_text case, not save any real work.
        try:
            _process_page(solution_pdf_bytes, page, job_id)
        except Exception as exc:
            any_page_failed = True
            errors.append(
                ExtractionError(
                    error_type=ExtractionErrorType.PAGE_PROCESSING_FAILED,
                    message=f"Solution page {page.page_number}: {exc}", page=page.page_number,
                )
            )

    t0 = time.perf_counter()
    questions, segmentation_errors = segment_questions(question_document, expected_max=expected_max)
    doc_stage_seconds["segmentation"] += time.perf_counter() - t0
    errors.extend(segmentation_errors)

    t0 = time.perf_counter()
    try:
        correct_answers, explanations, mapping_errors = map_answers_and_solutions(
            solution_document, expected_max=expected_max,
        )
    except SolutionPairingError as exc:
        correct_answers, explanations = {}, {}
        mapping_errors = [ExtractionError(error_type=ExtractionErrorType.ANSWER_MAPPING_FAILED, message=str(exc))]
        any_page_failed = True
    doc_stage_seconds["answer_key_mapping"] += time.perf_counter() - t0

    t0 = time.perf_counter()
    subject_classifier = SubjectClassifier()
    subject_loaded = subject_classifier.load()
    classification_confidence: dict[int, float] = {}
    subject_predictions: dict[int, str] = {}
    if subject_loaded:
        for q in questions:
            result = subject_classifier.predict(q.stem)
            classification_confidence[q.question_number] = result.confidence
            if result.label != "unclassified":
                subject_predictions[q.question_number] = result.label

    # Chapter — one model per subject (app/ml/classifiers/chapter_classifier.py),
    # so only questions with a real subject_prediction are even candidates;
    # a subject with no trained chapter model yet is skipped entirely rather
    # than guessing, matching subject's own "unclassified, not a guess" rule.
    chapter_predictions: dict[int, str] = {}
    chapter_confidence: dict[int, float] = {}
    questions_by_subject: dict[str, list] = {}
    for q in questions:
        subject = subject_predictions.get(q.question_number)
        if subject:
            questions_by_subject.setdefault(subject, []).append(q)
    for subject, subject_questions in questions_by_subject.items():
        chapter_classifier = ChapterClassifier(subject)
        if not chapter_classifier.load():
            continue
        for q in subject_questions:
            result = chapter_classifier.predict(q.stem)
            chapter_confidence[q.question_number] = result.confidence
            if result.label != "unclassified":
                chapter_predictions[q.question_number] = result.label

    # Difficulty — a single model over structured features (never raw text),
    # including whatever chapter was just predicted above (chapter_predictions
    # is empty for a question this loop hasn't reached yet, which the shared
    # feature builder treats as "no chapter known", same as a historical row
    # with chapter=None).
    difficulty_predictions: dict[int, str] = {}
    difficulty_confidence: dict[int, float] = {}
    difficulty_classifier = DifficultyClassifier()
    if difficulty_classifier.load():
        for q in questions:
            features = build_difficulty_features(
                stem=q.stem, option_count=len(q.options),
                explanation=explanations.get(q.question_number),
                chapter=chapter_predictions.get(q.question_number),
                has_table=bool(q.tables), has_diagram=bool(q.images),
            )
            result = difficulty_classifier.predict(features)
            difficulty_confidence[q.question_number] = result.confidence
            if result.label != "unclassified":
                difficulty_predictions[q.question_number] = result.label
    doc_stage_seconds["classification"] += time.perf_counter() - t0

    page_ocr_confidence = {r.page.page_number: r.ocr_confidence for r in page_results}
    layout_confidence_by_page = {r.page.page_number: r.layout_confidence for r in page_results}

    t0 = time.perf_counter()
    validation = validate_questions(
        questions,
        correct_answers=correct_answers,
        explanations=explanations,
        mapping_errors=mapping_errors,
        page_ocr_confidence=page_ocr_confidence,
        layout_confidence_by_page=layout_confidence_by_page,
        classification_confidence_by_question=classification_confidence,
        existing_fingerprints=existing_fingerprints,
    )
    doc_stage_seconds["validation"] += time.perf_counter() - t0
    errors.extend(mapping_errors)

    # "partial" means a real mix of success and failure — some pages
    # produced usable questions despite others failing. A run where
    # EVERY page failed (or where nothing failed but no anchors were ever
    # found) has nothing usable to call "partial success", so it's "failed"
    # either way. Real bug found while writing this phase's own
    # failed-page test: the earlier version called any page failure
    # "partial" even with zero surviving questions.
    if not questions:
        status = "failed"
    elif any_page_failed:
        status = "partial"
    else:
        status = "succeeded"

    return PipelineResult(
        question_document=question_document, solution_document=solution_document,
        page_results=page_results, validation=validation, errors=errors, status=status,
        correct_answers=correct_answers, explanations=explanations, subject_predictions=subject_predictions,
        chapter_predictions=chapter_predictions, difficulty_predictions=difficulty_predictions,
        chapter_confidence=chapter_confidence, difficulty_confidence=difficulty_confidence,
        stage_seconds=dict(doc_stage_seconds),
    )
