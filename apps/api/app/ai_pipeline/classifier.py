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

from google import genai
from google.genai import types
from google.genai.errors import ClientError

from app.ai_pipeline.prompts import CLASSIFICATION_SYSTEM_PROMPT, classification_user_prompt
from app.ai_pipeline.schemas import QuestionClassification
from app.core.config import get_settings

logger = logging.getLogger("conceptdna.classification")


def _client() -> genai.Client:
    settings = get_settings()
    settings.require("gemini_api_key")
    return genai.Client(api_key=settings.gemini_api_key)


def _is_quota_exhausted(exc: ClientError) -> bool:
    return exc.code == 429 and exc.status == "RESOURCE_EXHAUSTED"


def classify_question(
    stem_text: str,
    options: list[str],
    declared_topics: str | None = None,
) -> tuple[QuestionClassification, str]:
    """Classifies one question. Returns the classification plus which model
    produced it.

    Same per-model quota-fallback design as extract_page()
    (app/ai_pipeline/extractor.py) — settings.gemini_reasoning_models is an
    ordered chain, walked on 429 RESOURCE_EXHAUSTED only. Deliberately NOT
    sharing code with extractor.py: keeping extraction's fallback chain
    untouched (per instruction) outweighs deduplicating this ~15-line loop.

    Raises on any other failure rather than guessing — per the system
    prompt's own stated reason: a wrong topic tag silently corrupts a
    student's weakness profile, which is the entire product.
    """
    settings = get_settings()
    contents = [classification_user_prompt(stem_text, options, declared_topics)]
    config = types.GenerateContentConfig(
        system_instruction=CLASSIFICATION_SYSTEM_PROMPT,
        response_mime_type="application/json",
        response_schema=QuestionClassification,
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
            raise RuntimeError("Classification returned no parsed content.")
        return parsed, model

    raise RuntimeError("All Gemini models exhausted for classification.")
