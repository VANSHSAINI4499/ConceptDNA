"""Independent AI-verifier call: a SECOND, separate model checking the
solver's own work (app/ai_pipeline/solver.py) — never a rubber-stamp, see
VERIFIER_SYSTEM_PROMPT. Also receives the deterministic symbolic-check
result (app/ai_pipeline/deterministic_verifier.py) when one is available,
as one more independent signal, not a shortcut.
"""

import logging

from google.genai import types

from app.ai_pipeline.gemini_router import generate_with_fallback
from app.ai_pipeline.prompts import VERIFIER_SYSTEM_PROMPT, verifier_user_prompt
from app.ai_pipeline.schemas import SolverResult, VerifierResult
from app.core.config import get_settings

logger = logging.getLogger("conceptdna.verifier")


def _deterministic_summary(matched_option_order_index: int | None, checked: bool) -> str | None:
    if not checked:
        return None
    if matched_option_order_index is None:
        return "The derived answer did not symbolically match any option exactly."
    return f"The derived answer symbolically matches option index {matched_option_order_index} exactly."


def verify_solution(
    crop_png_bytes: bytes,
    stem_text: str,
    options: list[str],
    question_type: str,
    solver_result: SolverResult,
    *,
    deterministic_matched_option_order_index: int | None = None,
    deterministic_checked: bool = False,
    upload_id: str | None = None,
) -> tuple[VerifierResult, str]:
    """Independently checks one question's solver output. Returns the
    result plus which model produced it.

    Reuses settings.gemini_reasoning_models, routed through
    generate_with_fallback exactly like every other AI stage — no new
    provider, no hardcoded credentials.

    Uses the same reproducibility configuration as solve_question (see its
    docstring for the "best effort, not a guarantee" caveat) —
    settings.verification_temperature/verification_seed.
    """
    settings = get_settings()
    contents = [
        types.Part.from_bytes(data=crop_png_bytes, mime_type="image/png"),
        verifier_user_prompt(
            stem_text,
            options,
            question_type,
            solver_result.derived_answer,
            solver_result.selected_option_order_index,
            solver_result.reasoning,
            solver_result.confidence,
            _deterministic_summary(deterministic_matched_option_order_index, deterministic_checked),
        ),
    ]
    config = types.GenerateContentConfig(
        system_instruction=VERIFIER_SYSTEM_PROMPT,
        response_mime_type="application/json",
        response_schema=VerifierResult,
        temperature=settings.verification_temperature,
        seed=settings.verification_seed,
    )

    response, model = generate_with_fallback(
        settings.gemini_reasoning_models, contents, config, stage="verifier", upload_id=upload_id
    )

    parsed = response.parsed
    if parsed is None:
        raise RuntimeError("Independent-verifier call returned no parsed content.")
    return parsed, model
