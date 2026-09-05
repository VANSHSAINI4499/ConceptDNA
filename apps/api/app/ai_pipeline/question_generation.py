"""AI Question Studio's generation pass (ADMIN_PANEL_BUILD.md Phase 5):
writes one new question from scratch, on demand, against an admin-chosen
standard+subject+chapter+difficulty. Distinct from extraction/classification/
answer-key/validation — those all process an already-extracted question
against its own source image; this has no source image at all.

Same interim-Gemini rationale as every other AI stage (see extractor.py's
docstring / Memory.md), and shares the same model-fallback + key-rotation +
usage-tracking choke point (generate_with_fallback) rather than a separate
client.
"""

from google.genai import types

from app.ai_pipeline.gemini_router import generate_with_fallback
from app.ai_pipeline.prompts import QUESTION_GENERATION_SYSTEM_PROMPT, question_generation_user_prompt
from app.ai_pipeline.schemas import GeneratedQuestionDraft
from app.core.config import get_settings


def generate_question_draft(
    standard: str,
    subject: str,
    chapter: str,
    difficulty: str,
    topic: str | None = None,
) -> tuple[GeneratedQuestionDraft, str]:
    contents = question_generation_user_prompt(standard, subject, chapter, difficulty, topic)
    config = types.GenerateContentConfig(
        system_instruction=QUESTION_GENERATION_SYSTEM_PROMPT,
        response_mime_type="application/json",
        response_schema=GeneratedQuestionDraft,
    )
    response, model = generate_with_fallback(
        get_settings().gemini_reasoning_models, contents, config, stage="question_generation"
    )
    parsed = response.parsed
    if parsed is None:
        raise RuntimeError("Question generation returned no parsed content.")
    return parsed, model
