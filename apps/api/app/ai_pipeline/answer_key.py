"""AI answer-key generation: determines the correct option for an already-
extracted, already-classified question against its own stored crop image.

Interim: Google Gemini (see Memory.md — same interim-substitution rationale
as extractor.py/classifier.py/validator.py). Needs vision for the same
reason validation does — match_following/image_dependent/graph-based
questions can't be solved correctly from text alone.
"""

import logging

from google import genai
from google.genai import types
from google.genai.errors import ClientError

from app.ai_pipeline.prompts import ANSWER_KEY_SYSTEM_PROMPT, answer_key_user_prompt
from app.ai_pipeline.schemas import AnswerKeyResult
from app.core.config import get_settings

logger = logging.getLogger("conceptdna.answer_key")


def _client() -> genai.Client:
    settings = get_settings()
    settings.require("gemini_api_key")
    return genai.Client(api_key=settings.gemini_api_key)


def _is_quota_exhausted(exc: ClientError) -> bool:
    return exc.code == 429 and exc.status == "RESOURCE_EXHAUSTED"


def generate_answer_key(
    crop_png_bytes: bytes,
    stem_text: str,
    options: list[str],
    question_type: str,
    subject: str | None,
    chapter: str | None,
    topic: str | None,
) -> tuple[AnswerKeyResult, str]:
    """Determines the correct option for one question. Returns the result
    plus which model produced it.

    Reuses settings.gemini_reasoning_models — actually solving the question
    is a judgment/reasoning task, not high-volume OCR, same reasoning as
    classification/validation using this chain. Walked on 429
    RESOURCE_EXHAUSTED only, same fallback design as the other three AI
    stages. Deliberately not sharing code with extractor.py/classifier.py/
    validator.py — each stage's fallback loop stays untouched by the others.

    Raises on any other failure rather than guessing — silently marking a
    wrong answer as correct is worse than not generating one at all.
    """
    settings = get_settings()
    contents = [
        types.Part.from_bytes(data=crop_png_bytes, mime_type="image/png"),
        answer_key_user_prompt(stem_text, options, question_type, subject, chapter, topic),
    ]
    config = types.GenerateContentConfig(
        system_instruction=ANSWER_KEY_SYSTEM_PROMPT,
        response_mime_type="application/json",
        response_schema=AnswerKeyResult,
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
            raise RuntimeError("Answer-key generation returned no parsed content.")
        return parsed, model

    raise RuntimeError("All Gemini models exhausted for answer-key generation.")
