"""LOCAL_EXTRACTION_PIPELINE.md Phase 9 — validator: runs the checks that
apply once a question is fully assembled (segmented + mapped to an answer/
explanation + classified), on top of the errors question_segmenter.py and
answer_key_mapper.py already raised during their own stages. Never repairs
anything — every error found here is persisted (via the returned
`ValidatedQuestion.errors`), and routing below `extraction_review_threshold`
sends the question to `flagged`, never auto-approved (§0 rule, §9's own
"blocking, not advisory" framing — same principle
`app/ai_pipeline/pdf_ingest/validation.py` already applies to the Gemini
path, reused here via `compute_fingerprint` rather than re-deriving a
second duplicate-hash scheme).

**Known simplification, stated rather than hidden:** `text_confidence` is
the page's average OCR block confidence (computed by the caller from
ocr_processor's real per-block scores), not a per-question figure — this
pipeline's `ParsedQuestion` doesn't yet carry back-references to its own
source `Block`s (question_segmenter.py works from a flattened text stream,
matching pdf_ingest's own approach). Precise enough to gate confidence
sensibly; a real per-question OCR-confidence rollup is a disclosed
follow-up, not silently assumed equivalent.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.ai_pipeline.local_extraction.confidence import compute_confidence
from app.ai_pipeline.local_extraction.ir import (
    ConfidenceBreakdown,
    ExtractionError,
    ExtractionErrorType,
    ParsedQuestion,
)
from app.ai_pipeline.pdf_ingest.fingerprint import compute_fingerprint
from app.core.config import get_settings


@dataclass
class ValidatedQuestion:
    question: ParsedQuestion
    confidence: ConfidenceBreakdown
    errors: list[ExtractionError] = field(default_factory=list)
    status: str = "validated"  # "validated" | "flagged"
    fingerprint: str = ""
    is_duplicate: bool = False


@dataclass
class ValidationSummary:
    questions: list[ValidatedQuestion]
    validated_count: int
    flagged_count: int
    duplicate_count: int


def validate_questions(
    questions: list[ParsedQuestion],
    *,
    correct_answers: dict[int, str],
    explanations: dict[int, str],
    mapping_errors: list[ExtractionError],
    page_ocr_confidence: dict[int, float],
    layout_confidence_by_page: dict[int, float],
    classification_confidence_by_question: dict[int, float] | None = None,
    existing_fingerprints: frozenset[str] = frozenset(),
) -> ValidationSummary:
    settings = get_settings()
    classification_confidence_by_question = classification_confidence_by_question or {}
    mapping_errors_by_question: dict[int, list[ExtractionError]] = {}
    for err in mapping_errors:
        if err.question_number is not None:
            mapping_errors_by_question.setdefault(err.question_number, []).append(err)

    seen_fingerprints: dict[str, int] = {}
    validated: list[ValidatedQuestion] = []

    for q in questions:
        errors = list(q.errors) + mapping_errors_by_question.get(q.question_number, [])

        if q.question_number not in correct_answers:
            if not any(e.error_type == ExtractionErrorType.ANSWER_MAPPING_FAILED for e in errors):
                errors.append(
                    ExtractionError(
                        error_type=ExtractionErrorType.MISSING_CORRECT_ANSWER,
                        message=f"Question {q.question_number}: no correct answer available.",
                        question_number=q.question_number,
                    )
                )

        fingerprint = compute_fingerprint(q.stem, [o.text for o in q.options])
        is_duplicate = False
        if fingerprint in existing_fingerprints:
            is_duplicate = True
            errors.append(
                ExtractionError(
                    error_type=ExtractionErrorType.NEAR_DUPLICATE_QUESTION,
                    message=f"Question {q.question_number} matches an existing question in the bank.",
                    question_number=q.question_number, severity="warning",
                )
            )
        elif fingerprint in seen_fingerprints:
            is_duplicate = True
            errors.append(
                ExtractionError(
                    error_type=ExtractionErrorType.NEAR_DUPLICATE_QUESTION,
                    message=(
                        f"Question {q.question_number} duplicates question "
                        f"{seen_fingerprints[fingerprint]} in this same document."
                    ),
                    question_number=q.question_number, severity="warning",
                )
            )
        else:
            seen_fingerprints[fingerprint] = q.question_number

        page = q.source_pages[0] if q.source_pages else 0
        text_confidence = page_ocr_confidence.get(page, 0.0)
        layout_confidence = layout_confidence_by_page.get(page, 0.0)
        option_confidence = text_confidence  # same OCR pass produces both, honest re-use, not a separate guess
        mapping_confidence = 1.0 if q.question_number in correct_answers and q.question_number in explanations else 0.5
        classification_confidence = classification_confidence_by_question.get(q.question_number, 0.0)
        formula_confidence = 1.0 if not any(
            e.error_type == ExtractionErrorType.FORMULA_RECOGNITION_FAILED for e in errors
        ) else 0.3

        confidence = compute_confidence(
            text_confidence=text_confidence,
            option_confidence=option_confidence,
            layout_confidence=layout_confidence,
            formula_confidence=formula_confidence,
            mapping_confidence=mapping_confidence,
            classification_confidence=classification_confidence,
            errors=errors,
        )

        has_blocking_error = any(e.severity == "error" for e in errors)
        status = (
            "flagged"
            if has_blocking_error or confidence.overall < settings.extraction_review_threshold
            else "validated"
        )

        validated.append(
            ValidatedQuestion(
                question=q, confidence=confidence, errors=errors, status=status,
                fingerprint=fingerprint, is_duplicate=is_duplicate,
            )
        )

    validated_count = sum(1 for v in validated if v.status == "validated")
    flagged_count = len(validated) - validated_count
    duplicate_count = sum(1 for v in validated if v.is_duplicate)

    return ValidationSummary(
        questions=validated, validated_count=validated_count,
        flagged_count=flagged_count, duplicate_count=duplicate_count,
    )
