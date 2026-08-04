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
from app.ai_pipeline.prompts import CLASSIFICATION_SYSTEM_PROMPT, classification_user_prompt
from app.ai_pipeline.schemas import QuestionClassification
from app.core.config import get_settings

logger = logging.getLogger("conceptdna.classification")


def classify_question(
    stem_text: str,
    options: list[str],
    declared_topics: str | None = None,
    *,
    upload_id: str | None = None,
) -> tuple[QuestionClassification, str]:
    """Classifies one question. Returns the classification plus which model
    produced it.

    Same per-model quota-fallback design as extract_page()
    (app/ai_pipeline/extractor.py), plus automatic API-key rotation once
    every model is exhausted for the current key — both handled by
    generate_with_fallback (app/ai_pipeline/gemini_router.py), shared across
    all four AI stages rather than duplicated per stage.

    Raises on any other failure rather than guessing — per the system
    prompt's own stated reason: a wrong topic tag silently corrupts a
    student's weakness profile, which is the entire product.
    """
    contents = [classification_user_prompt(stem_text, options, declared_topics)]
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
