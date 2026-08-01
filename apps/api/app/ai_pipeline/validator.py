"""AI validation pass: re-examines an already-extracted, already-classified
question against its own stored crop image.

Interim: Google Gemini (see Memory.md — same interim-substitution rationale
as extractor.py/classifier.py). Unlike classification, this needs vision —
"does the extracted text match the image" and "does the crop contain the
correct figure" both require actually looking at the stored crop, not just
reasoning over text.
"""

import logging

from google import genai
from google.genai import types
from google.genai.errors import ClientError

from app.ai_pipeline.prompts import VALIDATION_SYSTEM_PROMPT, validation_user_prompt
from app.ai_pipeline.schemas import QuestionValidationResult
from app.core.config import get_settings

logger = logging.getLogger("conceptdna.validation")


def _client() -> genai.Client:
    settings = get_settings()
    settings.require("gemini_api_key")
    return genai.Client(api_key=settings.gemini_api_key)


def _is_quota_exhausted(exc: ClientError) -> bool:
    return exc.code == 429 and exc.status == "RESOURCE_EXHAUSTED"


def validate_question(
    crop_png_bytes: bytes,
    stem_text: str,
    options: list[str],
    subject: str | None,
    chapter: str | None,
    topic: str | None,
    difficulty: str | None,
    estimated_time_seconds: int | None,
) -> tuple[QuestionValidationResult, str]:
    """Validates one question against its stored crop image. Returns the
    validation result plus which model produced it.

    Reuses settings.gemini_reasoning_models — validation is a judgment task
    like classification, not high-volume OCR like extraction — walked on
    429 RESOURCE_EXHAUSTED only, same fallback design as the other two AI
    stages. Deliberately not sharing code with extractor.py/classifier.py:
    each stage's fallback loop stays untouched by the others, per instruction
    when classification was built.

    Raises on any other failure rather than guessing — a validator that
    silently passes everything when it can't actually tell is worse than no
    validator at all.
    """
    settings = get_settings()
    contents = [
        types.Part.from_bytes(data=crop_png_bytes, mime_type="image/png"),
        validation_user_prompt(stem_text, options, subject, chapter, topic, difficulty, estimated_time_seconds),
    ]
    config = types.GenerateContentConfig(
        system_instruction=VALIDATION_SYSTEM_PROMPT,
        response_mime_type="application/json",
        response_schema=QuestionValidationResult,
    )

    models = settings.gemini_reasoning_models
    for i, model in enumerate(models):
        # Bound to a local variable, not chained — see extractor.py's
        # _client()-chaining note (google-genai client-chaining bug).
        client = _client()
        try:
            response = client.models.generate_content(model=model, contents=contents, config=config)
        except ClientError as exc:
            if _is_quota_exhausted(exc) and i + 1 < len(models):
                logger.warning("Model %s exhausted, falling back to %s", model, models[i + 1])
                continue
            raise

        parsed = response.parsed
        if parsed is None:
            raise RuntimeError("Validation returned no parsed content.")
        return parsed, model

    raise RuntimeError("All Gemini models exhausted for validation.")
