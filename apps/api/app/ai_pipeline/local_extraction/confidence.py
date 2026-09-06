"""LOCAL_EXTRACTION_PIPELINE.md Phase 9 — a single, documented, deterministic
confidence function. Component scores are real measurements from earlier
stages (never re-derived here): OCR/recognition scores, layout detection
scores, the local classifiers' own ClassificationResult.confidence. Combined
with fixed, explained weights, then **hard-capped** for specific failure
classes — a failed answer mapping or an answer/solution conflict caps
overall confidence regardless of how clean the OCR was, because a
perfectly-read question with an unusable/wrong answer is not a usable
question. Averaging would let a great OCR score paper over that; a cap
can't be papered over.
"""

from __future__ import annotations

from app.ai_pipeline.local_extraction.ir import ConfidenceBreakdown, ExtractionError, ExtractionErrorType

# Weights sum to 1.0. Text/option confidence (what the student actually
# reads) outweighs layout and classification (which affect discoverability/
# categorization, not correctness of the question itself). Mapping and
# formula confidence are weighted lightly here because their real effect is
# via the hard caps below, not the weighted average — a mapping failure
# should not just nudge the score down, it should cap it.
WEIGHTS = {
    "text_confidence": 0.35,
    "option_confidence": 0.25,
    "layout_confidence": 0.10,
    "formula_confidence": 0.10,
    "mapping_confidence": 0.10,
    "classification_confidence": 0.10,
}

# A hard cap: no combination of otherwise-good component scores can push
# overall confidence above this value once the corresponding condition is
# true. Ordered least-to-most severe; the lowest applicable cap wins.
CAP_ANSWER_SOLUTION_CONFLICT = 0.30  # the extracted "correct answer" is actively contradicted
CAP_ANSWER_MAPPING_FAILED = 0.40     # no reliable correct answer at all
CAP_MISSING_STEM_OR_OPTIONS = 0.20   # not a usable question regardless of anything else
CAP_LOW_OCR_CONFIDENCE = 0.55        # the text itself might be wrong


def compute_confidence(
    text_confidence: float,
    option_confidence: float,
    layout_confidence: float,
    formula_confidence: float,
    mapping_confidence: float,
    classification_confidence: float,
    errors: list[ExtractionError],
) -> ConfidenceBreakdown:
    weighted_sum = (
        WEIGHTS["text_confidence"] * text_confidence
        + WEIGHTS["option_confidence"] * option_confidence
        + WEIGHTS["layout_confidence"] * layout_confidence
        + WEIGHTS["formula_confidence"] * formula_confidence
        + WEIGHTS["mapping_confidence"] * mapping_confidence
        + WEIGHTS["classification_confidence"] * classification_confidence
    )

    error_types = {e.error_type for e in errors}
    cap = 1.0
    if ExtractionErrorType.MISSING_STEM in error_types or ExtractionErrorType.MISSING_OPTIONS in error_types:
        cap = min(cap, CAP_MISSING_STEM_OR_OPTIONS)
    if ExtractionErrorType.ANSWER_SOLUTION_CONFLICT in error_types:
        cap = min(cap, CAP_ANSWER_SOLUTION_CONFLICT)
    if ExtractionErrorType.ANSWER_MAPPING_FAILED in error_types or ExtractionErrorType.MISSING_CORRECT_ANSWER in error_types:
        cap = min(cap, CAP_ANSWER_MAPPING_FAILED)
    if ExtractionErrorType.LOW_OCR_CONFIDENCE in error_types:
        cap = min(cap, CAP_LOW_OCR_CONFIDENCE)

    overall = min(weighted_sum, cap)

    return ConfidenceBreakdown(
        text_confidence=text_confidence,
        formula_confidence=formula_confidence,
        layout_confidence=layout_confidence,
        option_confidence=option_confidence,
        mapping_confidence=mapping_confidence,
        classification_confidence=classification_confidence,
        overall=overall,
    )
