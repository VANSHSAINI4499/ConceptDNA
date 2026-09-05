from datetime import datetime

from pydantic import BaseModel, Field


class GenerateAnalysisRequest(BaseModel):
    student_id: str
    test_id: str | None = None


class StudentAiAnalysisListItem(BaseModel):
    id: str
    student_id: str
    student_name: str
    test_id: str | None
    status: str
    summary: str | None
    model_used: str | None
    estimated_cost_usd: float | None
    created_at: datetime


class StudentAiAnalysisDetail(StudentAiAnalysisListItem):
    strengths: list[str] | None
    weaknesses: list[str] | None
    recommended_actions: list[str] | None
    prompt_snapshot: str | None
    raw_response_snapshot: str | None
    input_tokens: int | None
    output_tokens: int | None
    response_time_ms: int | None
    error_message: str | None
    generated_by: str


class AiAnalysisResult(BaseModel):
    """Structured Gemini output (app/ai_pipeline/gemini_router.py's
    generate_with_fallback, response_schema=AiAnalysisResult) — same
    structured-output convention as SolverResult/VerifierResult."""

    summary: str = Field(description="2-4 sentence plain-language summary of this student's current performance.")
    strengths: list[str] = Field(description="2-4 short bullet points naming genuine strengths, from the real data given.")
    weaknesses: list[str] = Field(description="2-4 short bullet points naming genuine weak areas, from the real data given.")
    recommended_actions: list[str] = Field(
        description="2-4 concrete, specific next actions this student should take, grounded in the data given."
    )
