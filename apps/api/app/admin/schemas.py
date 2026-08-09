from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel

# Must match app.questions.ingestion_models.JOB_STATUSES exactly — every job
# table shares that one status column definition, so a response schema that
# only lists a subset (as all five here once did, missing "paused" and
# "cancelled") 500s the instant a real job actually reaches one of the
# missing states, e.g. reconcile_stale_jobs marking a crashed job "paused".
JobStatusLiteral = Literal["queued", "running", "paused", "succeeded", "failed", "cancelled"]


class FailedPage(BaseModel):
    page_number: int
    error: str
    attempts: int


class ExtractionJobResponse(BaseModel):
    id: str
    status: JobStatusLiteral
    pages_total: int | None
    pages_done: int
    pages_failed: int
    failed_pages: list[FailedPage]
    questions_extracted: int
    quality_report: dict[str, Any] | None
    error_message: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class UploadResponse(BaseModel):
    id: str
    filename: str
    file_size_bytes: int
    page_count: int | None
    status: Literal["uploaded", "processing", "extracted", "failed"]
    created_at: datetime
    jobs: list[ExtractionJobResponse] = []


class FailedQuestion(BaseModel):
    question_id: str
    error: str
    attempts: int


class ClassificationJobCreate(BaseModel):
    # Omit or null to classify every currently-unclassified pending_review
    # question system-wide; set to scope the job to one upload's questions.
    upload_id: str | None = None


class ClassificationJobResponse(BaseModel):
    id: str
    status: JobStatusLiteral
    upload_id: str | None
    questions_total: int | None
    questions_done: int
    questions_remaining: int
    questions_failed: int
    questions_retried: int
    failed_questions: list[FailedQuestion]
    error_message: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class ValidationJobCreate(BaseModel):
    # Omit or null to validate every currently-unvalidated question
    # system-wide; set to scope the job to one upload's questions.
    upload_id: str | None = None


class ValidationJobResponse(BaseModel):
    id: str
    status: JobStatusLiteral
    upload_id: str | None
    questions_total: int | None
    questions_done: int
    questions_remaining: int
    questions_failed: int
    questions_retried: int
    failed_questions: list[FailedQuestion]
    error_message: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class AnswerKeyJobCreate(BaseModel):
    # Omit or null to generate answer keys for every currently-unanswered
    # question system-wide; set to scope the job to one upload's questions.
    upload_id: str | None = None


class AnswerKeyJobResponse(BaseModel):
    id: str
    status: JobStatusLiteral
    upload_id: str | None
    questions_total: int | None
    questions_done: int
    questions_remaining: int
    questions_failed: int
    questions_retried: int
    failed_questions: list[FailedQuestion]
    error_message: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class UnifiedAIJobCreate(BaseModel):
    # Omit or null to process every currently-unclassified question
    # system-wide; set to scope the job to one upload's questions.
    upload_id: str | None = None


class UnifiedAIJobResponse(BaseModel):
    id: str
    status: JobStatusLiteral
    upload_id: str | None
    questions_total: int | None
    questions_done: int
    questions_remaining: int
    questions_failed: int
    questions_retried: int
    failed_questions: list[FailedQuestion]
    error_message: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


# --- Question review (Phase 3, brought forward) ---

QuestionTypeLiteral = Literal[
    "single_correct",
    "assertion_reason",
    "statement_pair",
    "match_following",
    "multi_statement_count",
    "multi_part_numerical",
    "image_dependent",
]
OptionTypeLiteral = Literal["text", "image", "latex"]
QuestionStatusLiteral = Literal["pending_review", "approved", "rejected"]
# "manual": an admin/assistant hand-corrected the crop after automated
# embedded-image matching assigned the wrong region (or fell back to the
# whole page) — see app/ai_pipeline/crop_provider.py's docstring for when
# "full_page" itself gets chosen automatically.
CropSourceLiteral = Literal["embedded", "yolo", "full_page", "manual"]


class OptionResponse(BaseModel):
    id: str
    option_type: OptionTypeLiteral
    content: str
    is_correct: bool
    order_index: int
    label: str | None


class OptionUpdate(BaseModel):
    option_type: OptionTypeLiteral
    content: str
    is_correct: bool = False
    order_index: int
    label: str | None = None


class ValidationNotes(BaseModel):
    is_complete: bool
    all_options_present: bool
    missing_text_detected: bool
    numbering_correct: bool
    text_matches_image: bool
    question_notes: str
    subject_correct: bool
    chapter_correct: bool
    topic_correct: bool
    difficulty_reasonable: bool
    estimated_time_reasonable: bool
    classification_notes: str
    references_figure: bool
    figure_attached: bool
    crop_contains_correct_figure: bool
    diagram_notes: str


class AnswerKeyNotes(BaseModel):
    correct_option_order_index: int
    is_ambiguous: bool
    explanation: str
    reasoning: str


class QuestionListItem(BaseModel):
    id: str
    upload_id: str | None
    source_page_number: int | None
    source_question_number: int | None
    question_type: QuestionTypeLiteral
    subject: str | None
    chapter: str | None
    topic: str | None
    difficulty: str | None
    status: QuestionStatusLiteral
    confidence_score: float | None
    extraction_confidence: float | None
    classification_confidence: float | None
    validation_confidence: float | None
    answer_key_confidence: float | None
    needs_priority_review: bool
    extraction_model: str | None
    classification_model: str | None
    crop_source: CropSourceLiteral | None
    created_at: datetime


class QuestionDetailResponse(BaseModel):
    id: str
    upload_id: str | None
    source_page_number: int | None
    source_question_number: int | None
    question_type: QuestionTypeLiteral
    stem_text: str | None
    options: list[OptionResponse]
    subject: str | None
    chapter: str | None
    topic: str | None
    difficulty: str | None
    estimated_time_seconds: int | None
    status: QuestionStatusLiteral
    confidence_score: float | None
    extraction_confidence: float | None
    classification_confidence: float | None
    validation_confidence: float | None
    answer_key_confidence: float | None
    needs_priority_review: bool
    confidence_reasons: list[str]
    has_figure: bool
    structured_data: dict[str, Any]
    uncertainty_notes: str
    extraction_model: str | None
    classification_model: str | None
    classification_uncertainty_notes: str | None
    crop_source: CropSourceLiteral | None
    image_url: str
    validation_model: str | None
    validation_notes: ValidationNotes | None
    answer_key_model: str | None
    answer_key_notes: AnswerKeyNotes | None
    metadata: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime


class QuestionUpdate(BaseModel):
    stem_text: str | None = None
    subject: str | None = None
    chapter: str | None = None
    topic: str | None = None
    difficulty: str | None = None
    estimated_time_seconds: int | None = None
    options: list[OptionUpdate] | None = None


class QuestionRejectRequest(BaseModel):
    reason: str | None = None


class PaginatedQuestions(BaseModel):
    items: list[QuestionListItem]
    total: int
    page: int
    page_size: int


class BulkApproveRequest(BaseModel):
    confidence_threshold: float
    upload_id: str | None = None
    # Always true unless the Admin has already seen the preview and clicked
    # a real, explicit confirm — the API defaults to previewing, never
    # committing, so a caller can't accidentally skip the required look.
    dry_run: bool = True


class BulkApproveResponse(BaseModel):
    dry_run: bool
    count: int
    # Only populated on a dry run — a bounded sample, not the full id list,
    # since a real threshold match can be in the hundreds.
    sample_question_ids: list[str]
    skipped_no_correct_option: int


class JobReconcileResponse(BaseModel):
    # How many "running" rows of each job type were found stale (no
    # progress within the configured threshold) and flipped to "paused".
    extraction_jobs: int
    classification_jobs: int
    validation_jobs: int
    answer_key_jobs: int
    unified_ai_jobs: int
