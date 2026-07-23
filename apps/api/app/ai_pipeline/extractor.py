"""Vision-first extraction: rendered page image → structured questions.

Never called synchronously from a request — Rules.md requires extraction work
be queued (see workers/tasks.py).
"""

import base64
import logging

from openai import OpenAI

from app.ai_pipeline.prompts import EXTRACTION_SYSTEM_PROMPT, extraction_user_prompt
from app.ai_pipeline.schemas import PageExtraction
from app.core.config import get_settings

logger = logging.getLogger("conceptdna.extraction")


def _client() -> OpenAI:
    settings = get_settings()
    settings.require("openai_api_key")
    return OpenAI(api_key=settings.openai_api_key)


def extract_page(
    png_bytes: bytes,
    page_number: int,
    declared_topics: str | None = None,
) -> PageExtraction:
    """Read one page image into structured questions.

    Raises on API failure rather than returning empty — a silently empty page
    would look like "this page had no questions", which is indistinguishable
    from a real page of dropped content.
    """
    settings = get_settings()
    image_b64 = base64.b64encode(png_bytes).decode()

    response = _client().chat.completions.parse(
        model=settings.openai_extraction_model,
        messages=[
            {"role": "system", "content": EXTRACTION_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": extraction_user_prompt(page_number, declared_topics)},
                    {
                        "type": "image_url",
                        # "high" detail matters: superscripts like m s^-2 and
                        # subscripts in chemical formulas are exactly what gets
                        # lost at lower fidelity.
                        "image_url": {"url": f"data:image/png;base64,{image_b64}", "detail": "high"},
                    },
                ],
            },
        ],
        response_format=PageExtraction,
    )

    parsed = response.choices[0].message.parsed
    if parsed is None:
        raise RuntimeError(f"Extraction returned no parsed content for page {page_number}.")

    logger.info("Page %s: extracted %s question(s)", page_number, len(parsed.questions))
    return parsed


def read_declared_topics(text_layer_first_page: str) -> str | None:
    """Pulls the paper's own 'Topics Covered' block, when present.

    High-confidence when it exists but not guaranteed on every paper, so it is
    passed as a hint to the classifier rather than trusted as ground truth.
    """
    if "Topics Covered" not in text_layer_first_page:
        return None
    after = text_layer_first_page.split("Topics Covered", 1)[1]
    return after[:800].strip() or None
