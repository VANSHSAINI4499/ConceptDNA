"""Confidence scoring for extracted questions.

A model's self-reported confidence is necessary but not sufficient — it can be
confidently wrong. We combine it with deterministic structural checks that
don't depend on the model's judgement at all, and take the lower result.

Per Rules.md, low confidence never causes a question to be dropped or hidden;
it only changes where it lands in the review queue.
"""

import re
from dataclasses import dataclass, field

from app.ai_pipeline.schemas import AnswerKeyResult, ExtractedQuestion, QuestionValidationResult

# Below this, a question is surfaced for priority human review.
REVIEW_PRIORITY_THRESHOLD = 0.85

# NEET MCQs carry exactly four options. A different count means the extraction
# split, merged, or dropped something.
EXPECTED_OPTION_COUNT = 4

# Detects the collapsed-word-spacing defect (long unbroken letter runs).
_COLLAPSED_SPACING = re.compile(r"[A-Za-z]{25,}")


@dataclass
class ConfidenceResult:
    score: float
    reasons: list[str] = field(default_factory=list)

    @property
    def needs_priority_review(self) -> bool:
        return self.score < REVIEW_PRIORITY_THRESHOLD


def score_question(q: ExtractedQuestion, expected_number: int | None = None) -> ConfidenceResult:
    score = q.model_confidence
    reasons: list[str] = []

    if q.uncertainty_notes.strip():
        reasons.append(f"Model flagged uncertainty: {q.uncertainty_notes.strip()}")

    if len(q.options) != EXPECTED_OPTION_COUNT:
        score = min(score, 0.4)
        reasons.append(f"Expected {EXPECTED_OPTION_COUNT} options, extracted {len(q.options)}.")

    if not q.stem_text.strip():
        score = min(score, 0.2)
        reasons.append("Empty question stem.")

    if any(not o.content.strip() for o in q.options):
        score = min(score, 0.3)
        reasons.append("One or more options extracted empty.")

    # Duplicate option text usually means the same option was read twice.
    texts = [o.content.strip().lower() for o in q.options if o.option_type != "image"]
    if len(texts) != len(set(texts)):
        score = min(score, 0.5)
        reasons.append("Duplicate option content — options may have been misread.")

    if expected_number is not None and q.source_question_number != expected_number:
        score = min(score, 0.6)
        reasons.append(
            f"Question number {q.source_question_number} breaks the expected "
            f"sequence (expected {expected_number})."
        )

    if _COLLAPSED_SPACING.search(q.stem_text):
        score = min(score, 0.7)
        reasons.append("Collapsed word spacing in stem — segmentation may be imperfect.")

    # These types were mis-structured most often by text-based extraction, so
    # they get human eyes regardless of what the model reports.
    if q.question_type in ("match_following", "image_dependent", "multi_part_numerical"):
        score = min(score, 0.8)
        reasons.append(f"Type '{q.question_type}' always gets human verification.")

    if any(o.option_type == "image" for o in q.options):
        score = min(score, 0.75)
        reasons.append("Has image options — the graphic must be checked against the source crop.")

    if q.has_figure:
        score = min(score, 0.8)
        reasons.append("Stem depends on a figure.")

    return ConfidenceResult(score=round(max(0.0, min(1.0, score)), 3), reasons=reasons)


def score_validation(result: QuestionValidationResult) -> ConfidenceResult:
    """Same philosophy as score_question: the validator's own self-reported
    confidence is necessary but not sufficient — a False on any specific
    check pulls the score down regardless of what model_confidence claims."""
    score = result.model_confidence
    reasons: list[str] = []

    def _flag(condition: bool, cap: float, message: str) -> None:
        nonlocal score
        if condition:
            score = min(score, cap)
            reasons.append(message)

    _flag(not result.is_complete, 0.2, "Validator flagged the question as incomplete.")
    _flag(not result.all_options_present, 0.3, "Validator flagged one or more options as missing.")
    _flag(result.missing_text_detected, 0.4, "Validator detected missing text.")
    _flag(not result.numbering_correct, 0.5, "Validator flagged the question number as incorrect.")
    _flag(not result.text_matches_image, 0.3, "Validator flagged the extracted text as not matching the image.")
    _flag(not result.subject_correct, 0.5, "Validator flagged the subject as incorrect.")
    _flag(not result.chapter_correct, 0.6, "Validator flagged the chapter as incorrect.")
    _flag(not result.topic_correct, 0.7, "Validator flagged the topic as incorrect.")
    _flag(not result.difficulty_reasonable, 0.7, "Validator flagged the difficulty as unreasonable.")
    _flag(not result.estimated_time_reasonable, 0.8, "Validator flagged the estimated time as unreasonable.")
    _flag(
        result.references_figure and not result.figure_attached,
        0.2,
        "Validator flagged: question references a figure but none is attached.",
    )
    _flag(
        result.references_figure and not result.crop_contains_correct_figure,
        0.3,
        "Validator flagged the crop as showing the wrong figure.",
    )

    if result.question_notes:
        reasons.append(f"Question notes: {result.question_notes}")
    if result.classification_notes:
        reasons.append(f"Classification notes: {result.classification_notes}")
    if result.diagram_notes:
        reasons.append(f"Diagram notes: {result.diagram_notes}")

    return ConfidenceResult(score=round(max(0.0, min(1.0, score)), 3), reasons=reasons)


def score_answer_key(result: AnswerKeyResult) -> ConfidenceResult:
    """Same philosophy as score_validation/score_question: the model's own
    self-reported confidence is necessary but not sufficient. Unlike
    validation (which checks existing work), this stage is actually solving
    the question — an honest is_ambiguous=True caps the score regardless of
    what model_confidence claims, since a confident guess on a genuinely
    ambiguous question is exactly the failure mode this scoring exists to
    catch before it reaches a student."""
    score = result.model_confidence
    reasons: list[str] = []

    if result.is_ambiguous:
        score = min(score, 0.4)
        reasons.append("Model flagged this answer as ambiguous — more than one option looked defensible.")

    if result.reasoning:
        reasons.append(f"Reasoning: {result.reasoning}")

    return ConfidenceResult(score=round(max(0.0, min(1.0, score)), 3), reasons=reasons)


def compute_overall_confidence(
    extraction: float | None,
    classification: float | None = None,
    validation: float | None = None,
    answer_key: float | None = None,
) -> float | None:
    """The one field the review queue actually sorts/gates on
    (Question.confidence_score) — the lower of whichever sub-scores exist so
    far. Extraction-only today, extraction+classification once classified,
    all four once every stage has run; no behavior change for a question
    that hasn't reached a later stage yet, since a stage that hasn't run
    contributes nothing to the min()."""
    scores = [s for s in (extraction, classification, validation, answer_key) if s is not None]
    return min(scores) if scores else None
