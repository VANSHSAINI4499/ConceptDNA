import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base

UPLOAD_STATUSES = (
    "uploaded",       # PDF stored in object storage, nothing processed yet
    "processing",     # a worker is rendering/extracting
    "extracted",      # questions produced, sitting in the review queue
    "failed",         # see ExtractionJob.error_message
)

# Per Rules.md: a Celery failure must be visible to Admin, never just logged.
# "paused": the worker went silent (crash, kill, deploy) mid-run — detected
# by app/core/jobs.py's reconcile_stale_jobs via last_progress_at going
# stale, not something a job sets on itself. "cancelled": reserved for a
# future explicit stop-this-job action; not wired to anything yet.
JOB_STATUSES = ("queued", "running", "paused", "succeeded", "failed", "cancelled")


class Upload(Base):
    """A source question-paper PDF uploaded by an Admin."""

    __tablename__ = "uploads"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    filename: Mapped[str] = mapped_column(String, nullable=False)
    # Object key in the active storage backend (see app/core/storage.py) — the
    # original PDF is never discarded. Column name predates the current backend.
    r2_key: Mapped[str] = mapped_column(String, nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="RESTRICT"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        Enum(*UPLOAD_STATUSES, name="upload_status"), nullable=False, default="uploaded"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # Newest first — matches every other job list's ordering (see
    # admin/router.py's list_classification_jobs/list_validation_jobs/
    # list_answer_key_jobs/list_unified_jobs, all `.order_by(X.created_at.desc())`).
    # Extraction was the one holdout still ascending, so a retried upload's
    # admin detail page showed its oldest failed attempt (and stale error
    # message) before the succeeded one — and multi-upload-form.tsx's
    # `upload.jobs[0]` (meant to read "the current job") was silently
    # reading the oldest job instead of the latest.
    jobs: Mapped[list["ExtractionJob"]] = relationship(
        back_populates="upload", cascade="all, delete-orphan", order_by="ExtractionJob.created_at.desc()"
    )


class ExtractionJob(Base):
    """One background extraction run over an Upload.

    Kept separate from Upload so a re-run after a failure is a new row and the
    failure history stays auditable rather than being overwritten.
    """

    __tablename__ = "extraction_jobs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    upload_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("uploads.id", ondelete="CASCADE"), nullable=False
    )
    celery_task_id: Mapped[str | None] = mapped_column(String, nullable=True)
    status: Mapped[str] = mapped_column(
        Enum(*JOB_STATUSES, name="job_status"), nullable=False, default="queued"
    )
    pages_total: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Pages that completed successfully. Pages are now processed concurrently
    # (app/core/parallel.py) so this is a plain count, not a "highest page
    # number reached" — concurrent pages don't finish in page order.
    pages_done: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    questions_extracted: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Pages that failed even after their own independent retries: each entry
    # is {"page_number": int, "error": str, "attempts": int}. A non-empty list
    # is why the job is marked "failed" even when most pages succeeded — per
    # Rules.md, a partial failure must stay visible to Admin, not just the
    # pages that did work.
    failed_pages: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    # Populated once at the end of a successful/failed run (see
    # app/ai_pipeline/quality_report.py + workers/tasks.py's extract_upload):
    # expected/extracted counts, missing question numbers, per-page failures,
    # retry/suspicious-page counters. Null until the job actually finishes.
    quality_report: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Updated on every progress commit while running (see workers/tasks.py) —
    # app/core/jobs.py's reconcile_stale_jobs uses staleness here (not just
    # status="running") to tell an actually-dead worker apart from one still
    # genuinely in progress.
    last_progress_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    upload: Mapped["Upload"] = relationship(back_populates="jobs")

    @property
    def pages_failed(self) -> int:
        return len(self.failed_pages or [])
