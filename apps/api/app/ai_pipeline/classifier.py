"""AI classification pass: subject/chapter/topic/difficulty/estimated time
for an already-extracted question.

Interim: Google Gemini (see Memory.md — same interim-substitution rationale
as extractor.py: OpenAI is Architecture.md's documented long-term choice).
Scope is deliberately limited to what Architecture.md's data-flow section and
PRD.md's ingestion flow document — subject/chapter/topic/difficulty (+
estimated time) — nothing else (no subtopic, Bloom's taxonomy, cognitive
level; see Memory.md for that scope discussion).
"""

import logging

from google.genai import types

from app.ai_pipeline.gemini_router import generate_with_fallback
from app.ai_pipeline.prompts import (
    BATCH_CLASSIFICATION_SYSTEM_PROMPT,
    CLASSIFICATION_SYSTEM_PROMPT,
    batch_classification_user_prompt,
    classification_user_prompt,
)
from app.ai_pipeline.schemas import BatchClassificationResult, QuestionClassification
from app.core.config import get_settings

logger = logging.getLogger("conceptdna.classification")


def classify_question(
    crop_png_bytes: bytes,
    stem_text: str,
    options: list[str],
    question_type: str,
    declared_topics: str | None = None,
    *,
    upload_id: str | None = None,
) -> tuple[QuestionClassification, str]:
    """Classifies one question against its own stored crop image (same crop
    validate_question checks). Returns the classification plus which model
    produced it.

    Was text-only until real data showed why that's not enough: a
    match_following question's List-I/List-II table lives in
    extra["structured_data"], never in stem_text — text-only classification
    was guessing at those from an incomplete view, which is exactly why 28
    match_following questions came back with low classification confidence
    on the real baseline (see the Extraction Quality Report / Memory.md).
    Given the same image validation already uses, the classifier can read
    the table directly instead of guessing.

    Same per-model quota-fallback design as extract_page()
    (app/ai_pipeline/extractor.py), plus automatic API-key rotation once
    every model is exhausted for the current key — both handled by
    generate_with_fallback (app/ai_pipeline/gemini_router.py), shared across
    all four AI stages rather than duplicated per stage.

    Raises on any other failure rather than guessing — per the system
    prompt's own stated reason: a wrong topic tag silently corrupts a
    student's weakness profile, which is the entire product.
    """
    contents = [
        types.Part.from_bytes(data=crop_png_bytes, mime_type="image/png"),
        classification_user_prompt(stem_text, options, question_type, declared_topics),
    ]
    config = types.GenerateContentConfig(
        system_instruction=CLASSIFICATION_SYSTEM_PROMPT,
        response_mime_type="application/json",
        response_schema=QuestionClassification,
    )

    response, model = generate_with_fallback(
        get_settings().gemini_reasoning_models, contents, config, stage="classification", upload_id=upload_id
    )

    parsed = response.parsed
    if parsed is None:
        raise RuntimeError("Classification returned no parsed content.")
    return parsed, model


def classify_questions_batch(
    questions: list[tuple[int, str, list[str]]],
    declared_topics: str | None = None,
    *,
    upload_id: str | None = None,
) -> tuple[dict[int, QuestionClassification], str]:
    """Classifies multiple questions in ONE call — behind
    settings.classification_batch_size (default 1 = off, unbatched path
    unchanged). Returns {question_index: classification} plus which model
    produced it.

    Same fallback chain/key rotation as classify_question, via
    generate_with_fallback — recorded under a DISTINCT usage-tracking stage
    ("classification_batch") so cost/token/latency can be compared cleanly
    against the unbatched path before this ever becomes the default (see
    the approved optimization plan — nothing here is wired in yet).

    Raises if the model doesn't return exactly one classification per
    question_index requested — same "an honest failure beats a silently
    wrong result" philosophy as every other stage, and specifically
    reproducible: this is the exact position/index-integrity check the
    answer-key stage's real order_index bug already taught this project to
    never skip. A raise here is caught by run_concurrent's normal retry
    loop (a fresh call, possibly a different model in the fallback chain,
    gets another chance) rather than being silently accepted.
    """
    contents = [batch_classification_user_prompt(questions, declared_topics)]
    config = types.GenerateContentConfig(
        system_instruction=BATCH_CLASSIFICATION_SYSTEM_PROMPT,
        response_mime_type="application/json",
        response_schema=BatchClassificationResult,
    )

    response, model = generate_with_fallback(
        get_settings().gemini_reasoning_models, contents, config,
        stage="classification_batch", upload_id=upload_id,
    )

    parsed: BatchClassificationResult | None = response.parsed
    if parsed is None:
        raise RuntimeError("Batch classification returned no parsed content.")

    expected = {index for index, _, _ in questions}
    returned = {item.question_index for item in parsed.items}
    if returned != expected:
        raise ValueError(
            f"Batch classification index mismatch: expected {sorted(expected)}, got {sorted(returned)}."
        )

    return {item.question_index: item.classification for item in parsed.items}, model
