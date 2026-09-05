import json
import time
import uuid

from google.genai import types
from sqlalchemy.orm import Session

from app.ai_analysis.models import StudentAiAnalysis
from app.ai_analysis.schemas import AiAnalysisResult
from app.ai_pipeline.gemini_pricing import estimate_cost_usd
from app.ai_pipeline.gemini_router import generate_with_fallback
from app.analytics.service import compute_student_analytics
from app.auth.models import Profile
from app.core.config import get_settings
from app.tests.models import Attempt

SYSTEM_PROMPT = """\
You are a NEET (Indian medical entrance exam) test-prep tutor writing a short, honest performance \
analysis for one student, for an admin to review. You are given real aggregate statistics computed \
from that student's actual submitted tests and answers — never invent a number, name, or fact not \
present in the data. If the data is too sparse to say something meaningful (e.g. very few attempts), \
say so plainly rather than fabricating confident-sounding conclusions. Be specific and concrete \
(name real subjects/topics from the data), not generic ("practice more") — every recommended action \
must reference something actually visible in the given statistics."""


class StudentNotFoundError(Exception):
    pass


def _resolve_model_chain(db: Session, settings) -> list[str]:
    """The real, admin-configurable model preference (app/platform_settings'
    ai_model_choice), moved to the front of the shipped fallback chain when
    set — never a replacement for the chain (every other model stays as a
    real fallback if the preferred one fails/quota-exhausts)."""
    from app.platform_settings.service import get_or_create_settings

    chain = list(settings.gemini_reasoning_models)
    preferred = get_or_create_settings(db).ai_model_choice
    if preferred and preferred in chain:
        chain.remove(preferred)
        chain.insert(0, preferred)
    elif preferred:
        chain.insert(0, preferred)
    return chain


def _build_prompt(student: Profile, analytics_data: dict, attempt: Attempt | None) -> str:
    lines = [
        f"Student: {student.full_name} (standard: {student.standard or 'unknown'})",
        "",
        "Aggregate performance data (JSON):",
        json.dumps(analytics_data, indent=2, default=str),
    ]
    if attempt is not None:
        lines += [
            "",
            "This analysis is specifically about ONE test attempt:",
            f"- Status: {attempt.status}",
            f"- Score: {attempt.score if attempt.score is not None else 'not yet scored'}",
            f"- Submitted at: {attempt.submitted_at}",
        ]
    return "\n".join(lines)


def generate_analysis(
    db: Session, admin_id: uuid.UUID, student_id: uuid.UUID, test_id: uuid.UUID | None
) -> StudentAiAnalysis:
    """Runs one real Gemini call (generate_with_fallback, same choke point
    as the content pipeline) to produce a fresh analysis row. Always
    inserts a new row — success or failure — never overwrites a prior one
    (see StudentAiAnalysis's docstring)."""
    student = db.query(Profile).filter(Profile.id == student_id, Profile.role == "student").one_or_none()
    if student is None:
        raise StudentNotFoundError("No such student.")

    attempt: Attempt | None = None
    if test_id is not None:
        attempt = (
            db.query(Attempt)
            .filter(Attempt.student_id == student_id, Attempt.test_id == test_id)
            .order_by(Attempt.started_at.desc())
            .first()
        )

    analytics = compute_student_analytics(db, student_id)
    prompt = _build_prompt(student, analytics.model_dump(), attempt)

    settings = get_settings()
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        response_mime_type="application/json",
        response_schema=AiAnalysisResult,
    )

    started = time.monotonic()
    try:
        response, model = generate_with_fallback(
            _resolve_model_chain(db, settings), [prompt], config, stage="student_analysis"
        )
    except Exception as exc:  # noqa: BLE001 - a real gateway/quota failure, recorded below, never silently dropped
        elapsed_ms = int((time.monotonic() - started) * 1000)
        row = StudentAiAnalysis(
            student_id=student_id, test_id=test_id, status="failed",
            error_message=str(exc), prompt_snapshot=prompt, response_time_ms=elapsed_ms, generated_by=admin_id,
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        return row

    elapsed_ms = int((time.monotonic() - started) * 1000)
    parsed: AiAnalysisResult | None = response.parsed
    if parsed is None:
        row = StudentAiAnalysis(
            student_id=student_id, test_id=test_id, status="failed",
            error_message="Model returned no parsed content.", prompt_snapshot=prompt,
            raw_response_snapshot=getattr(response, "text", None), model_used=model,
            response_time_ms=elapsed_ms, generated_by=admin_id,
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        return row

    usage = response.usage_metadata
    input_tokens = usage.prompt_token_count if usage else None
    output_tokens = (
        (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0) if usage else None
    )
    cost = estimate_cost_usd(model, input_tokens, output_tokens) if input_tokens is not None else None

    row = StudentAiAnalysis(
        student_id=student_id, test_id=test_id, status="completed",
        summary=parsed.summary, strengths=parsed.strengths, weaknesses=parsed.weaknesses,
        recommended_actions=parsed.recommended_actions, model_used=model,
        prompt_snapshot=prompt, raw_response_snapshot=getattr(response, "text", None),
        input_tokens=input_tokens, output_tokens=output_tokens, estimated_cost_usd=cost,
        response_time_ms=elapsed_ms, generated_by=admin_id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row
