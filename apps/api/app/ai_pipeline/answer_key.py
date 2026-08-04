"""AI answer-key generation: determines the correct option for an already-
extracted, already-classified question against its own stored crop image.

Interim: Google Gemini (see Memory.md — same interim-substitution rationale
as extractor.py/classifier.py/validator.py). Needs vision for the same
reason validation does — match_following/image_dependent/graph-based
questions can't be solved correctly from text alone.
"""

import logging

from google.genai import types

from app.ai_pipeline.gemini_router import generate_with_fallback
from app.ai_pipeline.prompts import ANSWER_KEY_SYSTEM_PROMPT, answer_key_user_prompt
from app.ai_pipeline.schemas import AnswerKeyResult
from app.core.config import get_settings

logger = logging.getLogger("conceptdna.answer_key")


def generate_answer_key(
    crop_png_bytes: bytes,
    stem_text: str,
    options: list[str],
    question_type: str,
    subject: str | None,
    chapter: str | None,
    topic: str | None,
    *,
    upload_id: str | None = None,
) -> tuple[AnswerKeyResult, str]:
    """Determines the correct option for one question. Returns the result
    plus which model produced it.

    Reuses settings.gemini_reasoning_models — actually solving the question
    is a judgment/reasoning task, not high-volume OCR, same reasoning as
    classification/validation using this chain. Model fallback plus
    automatic API-key rotation once every model is exhausted for the
    current key are both handled by generate_with_fallback
    (app/ai_pipeline/gemini_router.py), shared across all four AI stages.

    Raises on any other failure rather than guessing — silently marking a
    wrong answer as correct is worse than not generating one at all.
    """
    contents = [
        types.Part.from_bytes(data=crop_png_bytes, mime_type="image/png"),
        answer_key_user_prompt(stem_text, options, question_type, subject, chapter, topic),
    ]
    config = types.GenerateContentConfig(
        system_instruction=ANSWER_KEY_SYSTEM_PROMPT,
        response_mime_type="application/json",
        response_schema=AnswerKeyResult,
    )

    response, model = generate_with_fallback(
        get_settings().gemini_reasoning_models, contents, config, stage="answer_key", upload_id=upload_id
    )

    parsed = response.parsed
    if parsed is None:
        raise RuntimeError("Answer-key generation returned no parsed content.")
    return parsed, model
