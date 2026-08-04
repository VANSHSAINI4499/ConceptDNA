"""AI validation pass: re-examines an already-extracted, already-classified
question against its own stored crop image.

Interim: Google Gemini (see Memory.md — same interim-substitution rationale
as extractor.py/classifier.py). Unlike classification, this needs vision —
"does the extracted text match the image" and "does the crop contain the
correct figure" both require actually looking at the stored crop, not just
reasoning over text.
"""

import logging

from google.genai import types

from app.ai_pipeline.gemini_router import generate_with_fallback
from app.ai_pipeline.prompts import VALIDATION_SYSTEM_PROMPT, validation_user_prompt
from app.ai_pipeline.schemas import QuestionValidationResult
from app.core.config import get_settings

logger = logging.getLogger("conceptdna.validation")


def validate_question(
    crop_png_bytes: bytes,
    stem_text: str,
    options: list[str],
    subject: str | None,
    chapter: str | None,
    topic: str | None,
    difficulty: str | None,
    estimated_time_seconds: int | None,
    *,
    upload_id: str | None = None,
) -> tuple[QuestionValidationResult, str]:
    """Validates one question against its stored crop image. Returns the
    validation result plus which model produced it.

    Reuses settings.gemini_reasoning_models — validation is a judgment task
    like classification, not high-volume OCR like extraction. Model fallback
    plus automatic API-key rotation once every model is exhausted for the
    current key are both handled by generate_with_fallback
    (app/ai_pipeline/gemini_router.py), shared across all four AI stages.

    Raises on any other failure rather than guessing — a validator that
    silently passes everything when it can't actually tell is worse than no
    validator at all.
    """
    contents = [
        types.Part.from_bytes(data=crop_png_bytes, mime_type="image/png"),
        validation_user_prompt(stem_text, options, subject, chapter, topic, difficulty, estimated_time_seconds),
    ]
    config = types.GenerateContentConfig(
        system_instruction=VALIDATION_SYSTEM_PROMPT,
        response_mime_type="application/json",
        response_schema=QuestionValidationResult,
    )

    response, model = generate_with_fallback(
        get_settings().gemini_reasoning_models, contents, config, stage="validation", upload_id=upload_id
    )

    parsed = response.parsed
    if parsed is None:
        raise RuntimeError("Validation returned no parsed content.")
    return parsed, model
