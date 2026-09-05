import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

ANALYSIS_STATUSES = ("completed", "failed")


class StudentAiAnalysis(Base):
    """One real Gemini-generated performance analysis (Phase 10,
    ADMIN_PANEL_BUILD.md) — admin-triggered only, never automatic or
    student-facing, since each row is a real paid Gemini call routed
    through the same generate_with_fallback choke point as the content
    pipeline (app/ai_pipeline/gemini_router.py), tagged
    stage="student_analysis" in ai_usage_events for the shared cost report.

    Append-only, like ai_usage_events: "regenerate" always inserts a new
    row rather than overwriting one, so cost/failure history is never
    lost. A failed generation still gets a row (status="failed",
    error_message set) — visible failure tracking, not a silently
    swallowed error.
    """

    __tablename__ = "student_ai_analyses"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    # Null means a whole-student analysis; set means scoped to one test's attempt.
    test_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tests.id", ondelete="CASCADE"), nullable=True
    )
    status: Mapped[str] = mapped_column(Enum(*ANALYSIS_STATUSES, name="student_ai_analysis_status"), nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    strengths: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    weaknesses: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    recommended_actions: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    model_used: Mapped[str | None] = mapped_column(String, nullable=True)
    # For "inspect prompt/response metadata" (ADMIN_PANEL_BUILD.md) — the
    # exact text sent and the raw JSON returned, not just the parsed result.
    prompt_snapshot: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_response_snapshot: Mapped[str | None] = mapped_column(Text, nullable=True)
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    estimated_cost_usd: Mapped[float | None] = mapped_column(Numeric(12, 8), nullable=True)
    response_time_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    generated_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
