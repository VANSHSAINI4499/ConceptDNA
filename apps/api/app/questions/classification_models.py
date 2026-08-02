import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

CLASSIFICATION_JOB_STATUSES = ("queued", "running", "paused", "succeeded", "failed", "cancelled")


class ClassificationJob(Base):
    """One classification run over a set of already-extracted questions.

    Scope is `upload_id` (classify just that upload's questions) or NULL
    (classify every currently-unclassified pending_review question,
    system-wide). Either way, question selection at run time is always
    `Question.subject IS NULL` — idempotent and resumable by construction: a
    question that's already been classified is never re-selected, so
    re-running the same (or a fresh) job just picks up wherever the last one
    left off, no separate "which questions are pending" state needed.
    """

    __tablename__ = "classification_jobs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    celery_task_id: Mapped[str | None] = mapped_column(String, nullable=True)
    status: Mapped[str] = mapped_column(
        Enum(*CLASSIFICATION_JOB_STATUSES, name="classification_job_status"), nullable=False, default="queued"
    )
    upload_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("uploads.id", ondelete="SET NULL"), nullable=True
    )
    questions_total: Mapped[int | None] = mapped_column(Integer, nullable=True)
    questions_done: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    questions_retried: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Same shape as ExtractionJob.failed_pages:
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
