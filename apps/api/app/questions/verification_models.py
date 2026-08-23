import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

VERIFICATION_JOB_STATUSES = ("queued", "running", "paused", "succeeded", "failed", "cancelled")


class VerificationJob(Base):
    """One independent-verification run over a set of already-answer-keyed
    questions (see app/ai_pipeline/verification_service.py). Structurally
    identical to UnifiedAIJob/AnswerKeyJob/ClassificationJob/ValidationJob on
    purpose — reuses reconcile_stale_jobs (app/core/jobs.py) and every
    job-list/detail admin endpoint pattern unchanged.

    Scope is `upload_id` or NULL (system-wide). Selection at run time is
    `Question.answer_key_confidence IS NOT NULL AND Question.verification_status
    IN ('unverified', 'failed')` — see verification_service.select_unverified.

    `force_reverify` + `question_ids`: an explicit, deliberate re-run of
    ALREADY-verified questions (e.g. after a solver/verifier prompt or
    config bump). Never implicit — force_reverify=True REQUIRES
    question_ids to be a non-empty list (enforced in
    verification_service.select_unverified, not just here), so a normal
    job can never accidentally mass-reverify the whole bank.
    """

    __tablename__ = "verification_jobs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    celery_task_id: Mapped[str | None] = mapped_column(String, nullable=True)
    status: Mapped[str] = mapped_column(
        Enum(*VERIFICATION_JOB_STATUSES, name="verification_job_status"), nullable=False, default="queued"
    )
    upload_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("uploads.id", ondelete="SET NULL"), nullable=True
    )
    questions_total: Mapped[int | None] = mapped_column(Integer, nullable=True)
    questions_done: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    questions_retried: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Same shape as every other job type's failed_questions:
    # [{"question_id", "error", "attempts"}, ...].
    failed_questions: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_progress_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    force_reverify: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # List of question-id strings — required (non-empty) whenever
    # force_reverify is True. Null/empty for a normal (non-force) job.
    question_ids: Mapped[list | None] = mapped_column(JSONB, nullable=True)

    @property
    def questions_failed(self) -> int:
        return len(self.failed_questions or [])

    @property
    def questions_remaining(self) -> int:
        if self.questions_total is None:
            return 0
        return max(0, self.questions_total - self.questions_done - self.questions_failed)
