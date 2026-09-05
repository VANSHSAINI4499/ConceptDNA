import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, Numeric, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.questions import ingestion_models as _ingestion_models  # noqa: F401 - registers Upload for the FK below

AI_USAGE_STAGES = (
    "extraction", "classification", "answer_key", "validation", "unified", "classification_batch",
    "solver", "verifier", "question_generation", "student_analysis",
)


class AiUsageEvent(Base):
    """One real Gemini API call, recorded at its single choke point
    (app/ai_pipeline/gemini_router.py's generate_with_fallback) — every
    stage (extraction/classification/answer_key/validation) goes through
    there, so this table gets a row per actual request with zero
    per-stage duplication of the recording logic.

    Recorded for BOTH successes and failures (success=False rows have
    token counts NULL and cost 0 — a rejected/quota-exhausted request
    isn't billed, but it's still real request volume worth seeing in a
    cost/usage report, e.g. to spot a fallback chain thrashing).

    upload_id is ON DELETE SET NULL, not CASCADE — deliberately the
    opposite of questions.upload_id (see migration 0010): a usage/cost
    event is a historical financial record of money actually spent: it
    should survive an upload being deleted, the same way you wouldn't
    delete a receipt just because you threw away what you bought.
    """

    __tablename__ = "ai_usage_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    stage: Mapped[str] = mapped_column(Enum(*AI_USAGE_STAGES, name="ai_usage_stage"), nullable=False)
    upload_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("uploads.id", ondelete="SET NULL"), nullable=True
    )
    key_index: Mapped[int] = mapped_column(Integer, nullable=False)
    model: Mapped[str] = mapped_column(String, nullable=False)
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    images_sent: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    response_time_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    estimated_cost_usd: Mapped[float | None] = mapped_column(Numeric(12, 8), nullable=True)
    success: Mapped[bool] = mapped_column(Boolean, nullable=False)
    error_type: Mapped[str | None] = mapped_column(String, nullable=True)
