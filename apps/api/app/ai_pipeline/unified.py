"""Unified AI processing: classifies, answers, and self-validates an
already-extracted question in ONE call, instead of the three separate
classification/answer-key/validation calls this replaces (each of which
independently re-sent the crop image and re-walked the model-fallback
chain). See app/ai_pipeline/schemas.py:UnifiedAIResult for why the output
composes the three original per-stage schemas verbatim rather than
inventing a new one.

Same shape as answer_key.py/classifier.py/validator.py: reuses
settings.gemini_reasoning_models (this is a reasoning task, not high-volume
OCR) and generate_with_fallback (app/ai_pipeline/gemini_router.py) for
model fallback + API-key rotation, unchanged.
"""

import logging

from google.genai import types

from app.ai_pipeline.gemini_router import generate_with_fallback
from app.ai_pipeline.prompts import UNIFIED_SYSTEM_PROMPT, unified_user_prompt
from app.ai_pipeline.schemas import UnifiedAIResult
from app.core.config import get_settings

logger = logging.getLogger("conceptdna.unified")


def generate_unified_result(
    crop_png_bytes: bytes,
    stem_text: str,
    options: list[str],
    question_type: str,
    declared_topics: str | None = None,
    *,
    upload_id: str | None = None,
) -> tuple[UnifiedAIResult, str]:
    """Classifies, answers, and self-validates one question. Returns the
    combined result plus which model produced it.

    Raises on any other failure rather than guessing — same "an honest
    failure beats a plausible-looking wrong answer" philosophy as every
    other stage in this pipeline.
    """
    contents = [
        types.Part.from_bytes(data=crop_png_bytes, mime_type="image/png"),
        unified_user_prompt(stem_text, options, question_type, declared_topics),
    ]
    config = types.GenerateContentConfig(
        system_instruction=UNIFIED_SYSTEM_PROMPT,
        response_mime_type="application/json",
        response_schema=UnifiedAIResult,
    )

    response, model = generate_with_fallback(
        get_settings().gemini_reasoning_models, contents, config, stage="unified", upload_id=upload_id
    )

    parsed = response.parsed
    if parsed is None:
        raise RuntimeError("Unified AI processing returned no parsed content.")
    return parsed, model
