import uuid
from datetime import date, datetime

from sqlalchemy import Date, DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.questions.models import STANDARDS

# Same six-value shape as every other job table in this app (ExtractionJob
# used a 4-value job_status once; every stage built since uses this fuller
# set) — kept local to this file per this codebase's own convention of not
# sharing enum-value tuples across job types even when identical (see
# classification_models.py's CLASSIFICATION_JOB_STATUSES vs. ingestion_models
# .JOB_STATUSES).
QUESTION_PAPER_INGESTION_JOB_STATUSES = ("queued", "running", "paused", "succeeded", "failed", "cancelled", "partial")
# Both engines stay, permanently — real, explicit per-job admin choice
# (LOCAL_EXTRACTION_PIPELINE.md Phase 14, revised per direct user
# instruction not to remove the Gemini path). "gemini" here is this job
# table's own naming for the original text-layer/Gemini-vision-fallback
# pipeline (app/ai_pipeline/pdf_ingest.run_ingestion) — matching the
# existing `document_extraction_engine` setting's naming exactly.
QUESTION_PAPER_EXTRACTION_ENGINES = ("local", "gemini")

DOCUMENT_TYPES = ("question_paper", "answer_key_solutions")
SOURCE_TYPES = ("manual_upload", "google_drive")
# Google Drive is not implemented yet (QUESTION-BANK-PIPELINE-PLAN.md §0) —
# the value exists now so source_type never needs a migration to add it later.
TEST_PAPER_INGESTION_STATUSES = (
    "uploaded",
    "processing",
    "extracting",
    "mapping",
    "validating",
    "needs_review",
    "completed",
    "failed",
)


class SourceDocument(Base):
    """One uploaded PDF (question paper OR answer-key-and-solutions), the new
    pipeline's audit trail — separate from `Upload` (app/questions/
    ingestion_models.py), which stays exactly as-is for the old vision-first
    single-PDF pipeline. Two SourceDocument rows (one per document_type) are
    paired into a single TestPaper.

    `source_folder_label` is intentionally not named "milestone" or "batch":
    both words are already taken by unrelated, real features in this
    codebase (Test.test_type == "milestone" full-length tests; the planned
    admin student-cohort "batch" concept) — this field is pure audit
    metadata for "which folder the PDF came from" and must never be read by
    any classification or test-generation query.
    """

    __tablename__ = "source_documents"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    file_name: Mapped[str] = mapped_column(String, nullable=False)
    # Dedupe/idempotency (plan §6): a unique index below rejects re-uploading
    # the byte-identical file outright (409) — see app/questions/ingestion
    # service's reingest flow (Phase 4) for the explicit re-ingestion path.
    file_hash: Mapped[str] = mapped_column(String, nullable=False)
    document_type: Mapped[str] = mapped_column(Enum(*DOCUMENT_TYPES, name="document_type"), nullable=False)
    source_type: Mapped[str] = mapped_column(
        Enum(*SOURCE_TYPES, name="source_type"), nullable=False, default="manual_upload"
    )
    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="RESTRICT"), nullable=False
    )
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # The standard chosen by the Admin at upload time — always required here
    # (never legacy/backfilled data), unlike Question.standard above.
    category_at_ingestion: Mapped[str] = mapped_column(
        Enum(*STANDARDS, name="academic_standard"), nullable=False
    )
    source_folder_label: Mapped[str | None] = mapped_column(String, nullable=True)
    source_page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)


class TestPaper(Base):
    """Metadata about the original source paper — admin/audit visibility
    ("which paper did this question come from"), never a question-bank
    partition. No code path in test generation may query by this table or
    any of its fields (plan §7 Phase 9).
    """

    __tablename__ = "test_papers"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    test_name: Mapped[str] = mapped_column(String, nullable=False)
    phase: Mapped[str | None] = mapped_column(String, nullable=True)
    test_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    test_code: Mapped[str | None] = mapped_column(String, nullable=True)
    standard: Mapped[str] = mapped_column(Enum(*STANDARDS, name="academic_standard"), nullable=False)
    source_question_document_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("source_documents.id", ondelete="SET NULL"), nullable=True
    )
    source_solution_document_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("source_documents.id", ondelete="SET NULL"), nullable=True
    )
    ingestion_status: Mapped[str] = mapped_column(
        Enum(*TEST_PAPER_INGESTION_STATUSES, name="test_paper_ingestion_status"),
        nullable=False,
        default="uploaded",
    )
    # Free text deliberately, not an enum: validation outcomes (plan §5) are
    # a list of check failures, not a fixed small set of states the way
    # ingestion_status is — pinning this to an enum now would mean guessing
    # at values Phase 6 hasn't defined yet.
    validation_status: Mapped[str | None] = mapped_column(String, nullable=True)
    total_questions: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class QuestionPaperIngestionJob(Base):
    """One run of the new pipeline (pairing -> extract -> map -> validate ->
    persist) against a TestPaper. Dedicated job table, matching the
    established one-table-per-stage convention (ExtractionJob/
    ClassificationJob/AnswerKeyJob/ValidationJob/UnifiedAIJob/VerificationJob)
    rather than repurposing TestPaper.ingestion_status as the job tracker —
    TestPaper stays the paper's own stable identity/metadata; this table is
    the (retriable, failure-history-preserving) process of populating it.
    `TestPaper.ingestion_status` is updated in lockstep as a coarse mirror —
    same relationship as Upload.status/ExtractionJob.status in the old
    pipeline.
    """

    __tablename__ = "question_paper_ingestion_jobs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    celery_task_id: Mapped[str | None] = mapped_column(String, nullable=True)
    status: Mapped[str] = mapped_column(
        Enum(*QUESTION_PAPER_INGESTION_JOB_STATUSES, name="question_paper_ingestion_job_status"),
        nullable=False,
        default="queued",
    )
    test_paper_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("test_papers.id", ondelete="CASCADE"), nullable=False
    )
    # LOCAL_EXTRACTION_PIPELINE.md Phase 14 — a real, explicit per-job
    # choice (not just a global default) between the local OCR/ML engine
    # and the original text-layer/Gemini-vision-fallback engine. The
    # worker reads THIS field to decide which pipeline runs — never the
    # global `document_extraction_engine` setting, which only supplies the
    # default at job-creation time.
    extraction_engine: Mapped[str] = mapped_column(
        Enum(*QUESTION_PAPER_EXTRACTION_ENGINES, name="question_paper_extraction_engine"),
        nullable=False,
        default="local",
    )
    # The exact build_report() output (plan §3/§4 shape) once finished.
    report: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # LOCAL_EXTRACTION_PIPELINE.md Phase 10 — real per-page progress for the
    # local (OCR-based) engine; null for a run through the original
    # text-layer engine, which has no comparable per-page stage boundary
    # (see app/ai_pipeline/pdf_ingest/ingestion_job_service.py's own
    # "known simplification" docstring note).
    pages_done: Mapped[int | None] = mapped_column(Integer, nullable=True)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    current_stage: Mapped[str | None] = mapped_column(String, nullable=True)
    # LOCAL_EXTRACTION_PIPELINE.md Phase 12 — retry support. The original
    # filenames aren't derivable any other way for a job that failed before
    # ever creating a SourceDocument row.
    question_filename: Mapped[str | None] = mapped_column(String, nullable=True)
    solution_filename: Mapped[str | None] = mapped_column(String, nullable=True)
    retried_from_job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("question_paper_ingestion_jobs.id"), nullable=True
    )
