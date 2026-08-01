"""Vision-first extraction: rendered page image → structured questions.

Interim: Google Gemini. See Memory.md — OpenAI is the documented long-term
choice (Architecture.md) but this targets Gemini for now because OpenAI
credentials aren't available yet.

Never called synchronously from a request — Rules.md requires extraction work
be queued (see workers/tasks.py).
"""

import json
import logging

from google import genai
from google.genai import types
from google.genai.errors import ClientError
from pydantic import BaseModel, Field

from app.ai_pipeline.prompts import EXTRACTION_SYSTEM_PROMPT, extraction_user_prompt
from app.ai_pipeline.schemas import ExtractedOption, ExtractedQuestion, OptionType, PageExtraction, QuestionType
from app.core.config import get_settings

logger = logging.getLogger("conceptdna.extraction")


class ExtractionQualityError(RuntimeError):
    """A page's extraction was accepted by the model (no API error, valid
    JSON) but is implausible on its face — zero questions from a content
    page, or a question whose structured_data doesn't match its own type's
    contract. Raised so the existing per-page retry (workers/tasks.py's
    PAGE_MAX_RETRIES via run_concurrent) treats it exactly like any other
    failure and retries from scratch, instead of the confidently-wrong empty
    result silently passing as "succeeded" — the actual root cause found
    auditing the real baseline (see Memory.md): 4 of 18 pages returned a
    validly-parsed empty array, and 3 of them extracted perfectly on the very
    next attempt."""


def _validate_question_structure(q: ExtractedQuestion) -> str | None:
    """Per-type structural sanity check on top of whatever the schema itself
    already enforces. Returns a reason string on failure, None on pass.

    Deliberately narrow: only the types where a real structural drift has
    actually been observed in production data get a check. structured_data
    stays free-form by design (see schemas.py's ExtractedQuestion docstring)
    — this checks the shape it's supposed to have for its type, it doesn't
    impose a new one.
    """
    if q.question_type == "match_following":
        list_i = q.structured_data.get("list_i")
        list_ii = q.structured_data.get("list_ii")
        if not list_i or not list_ii:
            return (
                f"match_following question {q.source_question_number} is missing "
                f"list_i/list_ii in structured_data (got keys: {list(q.structured_data.keys())})"
            )
    elif q.question_type == "assertion_reason":
        lowered = q.stem_text.lower()
        if "assertion" not in lowered or "reason" not in lowered:
            return (
                f"assertion_reason question {q.source_question_number} has no "
                "assertion/reason markers in stem_text"
            )
    elif q.question_type == "image_dependent":
        if not q.has_figure:
            return (
                f"image_dependent question {q.source_question_number} has "
                "has_figure=False, which is internally inconsistent"
            )
    return None


# Gemini's Developer API (as opposed to Vertex AI Enterprise mode) rejects any
# schema with an open-ended object (`additionalProperties`), which is exactly
# what a pydantic `dict` field produces. Verified empirically: passing
# `PageExtraction` directly raises "additionalProperties is only supported in
# Gemini Enterprise Agent Platform mode". So the wire schema carries
# `structured_data` as a JSON-encoded string instead of a nested object, and
# gets decoded back into a dict below.
class _WireOption(BaseModel):
    order_index: int
    label: str
    option_type: OptionType
    content: str


class _WireQuestion(BaseModel):
    source_question_number: int
    question_type: QuestionType
    stem_text: str
    options: list[_WireOption]
    has_figure: bool = False
    structured_data_json: str = Field(
        default="{}",
        description=(
            "Free-form structured data AS A JSON-ENCODED STRING (escaped), e.g. "
            '\'{"list_i": {"A": "..."}, "list_ii": {"I": "..."}}\' for '
            "match_following questions. Use '{}' when not applicable. Must be a "
            "string, not a nested object."
        ),
    )
    model_confidence: float = Field(ge=0.0, le=1.0)
    uncertainty_notes: str = ""


class _WirePageExtraction(BaseModel):
    questions: list[_WireQuestion] = Field(default_factory=list)
    continues_from_previous_page: bool = False
    continues_onto_next_page: bool = False


def _client() -> genai.Client:
    settings = get_settings()
    settings.require("gemini_api_key")
    return genai.Client(api_key=settings.gemini_api_key)


def _to_page_extraction(wire: _WirePageExtraction) -> PageExtraction:
    return PageExtraction(
        questions=[
            ExtractedQuestion(
                source_question_number=q.source_question_number,
                question_type=q.question_type,
                stem_text=q.stem_text,
                options=[
                    ExtractedOption(
                        order_index=o.order_index,
                        label=o.label,
                        option_type=o.option_type,
                        content=o.content,
                    )
                    for o in q.options
                ],
                has_figure=q.has_figure,
                structured_data=json.loads(q.structured_data_json or "{}"),
                model_confidence=q.model_confidence,
                uncertainty_notes=q.uncertainty_notes,
            )
            for q in wire.questions
        ],
        continues_from_previous_page=wire.continues_from_previous_page,
        continues_onto_next_page=wire.continues_onto_next_page,
    )


def _is_quota_exhausted(exc: ClientError) -> bool:
    return exc.code == 429 and exc.status == "RESOURCE_EXHAUSTED"


def extract_page(
    png_bytes: bytes,
    page_number: int,
    declared_topics: str | None = None,
) -> tuple[PageExtraction, str]:
    """Read one page image into structured questions.

    Raises on API failure rather than returning empty — a silently empty page
    would look like "this page had no questions", which is indistinguishable
    from a real page of dropped content.

    Returns the extraction plus which model actually produced it: Gemini's
    free-tier quota is metered per-model (verified: `quotaDimensions.model` in
    the 429 response), so `settings.gemini_extraction_models` is an ordered
    fallback chain — a model exhausted for the day doesn't stop the run, it
    just moves to the next one. Any error OTHER than quota exhaustion still
    raises immediately; this is a quota workaround, not a catch-all retry.
    """
    settings = get_settings()
    contents = [
        types.Part.from_bytes(data=png_bytes, mime_type="image/png"),
        extraction_user_prompt(page_number, declared_topics),
    ]
    config = types.GenerateContentConfig(
        system_instruction=EXTRACTION_SYSTEM_PROMPT,
        response_mime_type="application/json",
        response_schema=_WirePageExtraction,
    )

    models = settings.gemini_extraction_models
    for i, model in enumerate(models):
        # Must be bound to a local variable, not chained (`_client().models...`):
        # `Client.models` appears to hold only a weak back-reference to its
        # parent, so chaining lets the temporary `Client` get garbage-collected
        # — which closes its underlying httpx client via `__del__` — before the
        # call below runs. Verified empirically: chaining fails deterministically
        # with "Cannot send a request, as the client has been closed."; binding
        # first does not.
        client = _client()
        try:
            response = client.models.generate_content(model=model, contents=contents, config=config)
        except ClientError as exc:
            if _is_quota_exhausted(exc) and i + 1 < len(models):
                logger.warning("Model %s exhausted, falling back to %s", model, models[i + 1])
                continue
            raise

        wire = response.parsed
        if wire is None:
            raise RuntimeError(f"Extraction returned no parsed content for page {page_number}.")

        parsed = _to_page_extraction(wire)
        logger.info("Page %s: extracted %s question(s) via %s", page_number, len(parsed.questions), model)
        return parsed, model

    raise RuntimeError(f"All Gemini models exhausted for page {page_number}.")


def read_declared_topics(text_layer_first_page: str) -> str | None:
    """Pulls the paper's own 'Topics Covered' block, when present.

    High-confidence when it exists but not guaranteed on every paper, so it is
    passed as a hint to the classifier rather than trusted as ground truth.
    """
    if "Topics Covered" not in text_layer_first_page:
        return None
    after = text_layer_first_page.split("Topics Covered", 1)[1]
    return after[:800].strip() or None
