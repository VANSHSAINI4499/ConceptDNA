"""Independent-solver call: re-derives a question's answer from scratch, as
a SEPARATE model call from answer-key generation, with no access to the
existing answer_key/reasoning/explanation at all (see this function's own
signature — there is no parameter to pass it). This is what makes "must
NOT be given the existing correct answer as a trusted truth" true by
construction, not just by prompt instruction.

Same Gemini-only, generate_with_fallback-routed pattern as every other AI
pipeline stage — see app/ai_pipeline/answer_key.py for the reference shape
this mirrors.
"""

import logging

from google.genai import types

from app.ai_pipeline.gemini_router import generate_with_fallback
from app.ai_pipeline.prompts import SOLVER_SYSTEM_PROMPT, solver_user_prompt
from app.ai_pipeline.schemas import SolverResult
from app.core.config import get_settings

logger = logging.getLogger("conceptdna.solver")


def solve_question(
    crop_png_bytes: bytes,
    stem_text: str,
    options: list[str],
    question_type: str,
    subject: str | None,
    chapter: str | None,
    topic: str | None,
    *,
    upload_id: str | None = None,
) -> tuple[SolverResult, str]:
    """Independently re-derives the correct option for one question. Returns
    the result plus which model produced it.

    Reuses settings.gemini_reasoning_models — same reasoning as answer-key
    generation: solving is a judgment task, not high-volume OCR. Model
    fallback plus automatic API-key rotation are handled by
    generate_with_fallback (app/ai_pipeline/gemini_router.py), shared
    across every AI stage.

    Uses settings.verification_temperature (0.0) and settings.verification_seed
    to minimize unnecessary run-to-run variation — this is Gemini's own
    "best effort" reproducibility configuration, NOT a guarantee of
    identical output: the same input can still land on a different model
    in the fallback chain depending on quota state, and even the same
    model at temperature=0 can occasionally vary (verified empirically —
    see Memory.md's solver-stability investigation). The goal here is
    "minimize variation", not "pretend determinism is guaranteed".

    Raises on any other failure rather than guessing — silently treating a
    failed solve as SOLVED would defeat the entire point of this stage.
    """
    settings = get_settings()
    contents = [
        types.Part.from_bytes(data=crop_png_bytes, mime_type="image/png"),
        solver_user_prompt(stem_text, options, question_type, subject, chapter, topic),
    ]
    config = types.GenerateContentConfig(
        system_instruction=SOLVER_SYSTEM_PROMPT,
        response_mime_type="application/json",
        response_schema=SolverResult,
        temperature=settings.verification_temperature,
        seed=settings.verification_seed,
    )

    response, model = generate_with_fallback(
        settings.gemini_reasoning_models, contents, config, stage="solver", upload_id=upload_id
    )

    parsed = response.parsed
    if parsed is None:
        raise RuntimeError("Independent-solver call returned no parsed content.")
    return parsed, model
