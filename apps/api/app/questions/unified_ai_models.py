import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

UNIFIED_AI_JOB_STATUSES = ("queued", "running", "paused", "succeeded", "failed", "cancelled")


class UnifiedAIJob(Base):
    """One unified-AI-processing run over a set of already-extracted
    questions — replaces the separately-triggered classification/
    answer-key/validation job trio with one job that makes exactly one AI
    call per question (see app/ai_pipeline/unified_service.py). Structurally
    identical to AnswerKeyJob/ClassificationJob/ValidationJob on purpose —
    reuses reconcile_stale_jobs (app/core/jobs.py) and every job-list/detail
    admin endpoint pattern unchanged.

    Scope is `upload_id` or NULL (system-wide). Selection at run time is
    `Question.subject IS NULL` — classification is always produced by this
    stage, so that's the same idempotent/resumable-by-construction anchor
    classification's own job used before it.
    """

    __tablename__ = "unified_ai_jobs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    celery_task_id: Mapped[str | None] = mapped_column(String, nullable=True)
    status: Mapped[str] = mapped_column(
        Enum(*UNIFIED_AI_JOB_STATUSES, name="unified_ai_job_status"), nullable=False, default="queued"
    )
    upload_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("uploads.id", ondelete="SET NULL"), nullable=True
    )
    questions_total: Mapped[int | None] = mapped_column(Integer, nullable=True)
    questions_done: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    questions_retried: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Same shape as the other three job types' failed_questions:
    # [{"question_id", "error", "attempts"}, ...].
    failed_questions: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Updated on every progress commit while running — see
    # app/core/jobs.py's reconcile_stale_jobs.
    last_progress_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    @property
    def questions_failed(self) -> int:
        return len(self.failed_questions or [])

    @property
    def questions_remaining(self) -> int:
        if self.questions_total is None:
            return 0
        return max(0, self.questions_total - self.questions_done - self.questions_failed)
