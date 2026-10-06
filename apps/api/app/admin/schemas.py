from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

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
    upload_id: str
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


class VerificationJobCreate(BaseModel):
    # Omit or null to independently verify every currently-unverified,
    # already-answer-keyed question system-wide; set to scope to one
    # upload's questions.
    upload_id: str | None = None
    # Explicit re-verification of ALREADY-verified questions — never
    # implicit. force_reverify=True requires question_ids to be non-empty
    # (enforced server-side in verification_service.select_unverified, not
    # just here) so a normal job can never accidentally mass-reverify.
    force_reverify: bool = False
    question_ids: list[str] | None = None


class VerificationJobResponse(BaseModel):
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


class QuestionPaperIngestionJobResponse(BaseModel):
    id: str
    # LOCAL_EXTRACTION_PIPELINE.md Phase 10 — "partial" is only ever valid
    # for this one job table's real Postgres enum (migration 0046), not the
    # shared JobStatusLiteral the older Gemini-pipeline job tables use.
    status: JobStatusLiteral | Literal["partial"]
    # Phase 14 — the real, explicit per-job choice this job ran (or will
    # run) with. Never inferred from the global default after the fact.
    extraction_engine: Literal["local", "gemini"]
    test_paper_id: str
    # The exact build_report() shape (plan §3/§4) once the job finishes —
    # {success, status, standard, total_questions, subjects, answers_mapped,
    # explanations_mapped, duplicates, needs_review}, or the failure shape
    # {success, status, errors} if pairing/extraction itself failed. Null
    # while still queued/running. The local engine's own report shape is
    # {success, total_questions, validated_count, flagged_count,
    # duplicate_count, errors} — see _run_local_extraction_job.
    report: dict[str, Any] | None
    error_message: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    pages_done: int | None = None
    page_count: int | None = None
    current_stage: str | None = None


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
# "extracted"/"draft" are AI Question Studio's pre-review states (Phase 5,
# admin-decided scoping) — "approved" stays the one and only
# student-eligibility gate everywhere it's already checked.
QuestionStatusLiteral = Literal["draft", "extracted", "pending_review", "approved", "rejected"]
# "manual": an admin/assistant hand-corrected the crop after automated
# embedded-image matching assigned the wrong region (or fell back to the
# whole page) — see app/ai_pipeline/crop_provider.py's docstring for when
# "full_page" itself gets chosen automatically.
CropSourceLiteral = Literal["embedded", "yolo", "full_page", "manual"]


class OptionResponse(BaseModel):
    id: str
    option_type: OptionTypeLiteral
    content: str
    # A real, admin-cropped asset — see POST .../crop-image. Never set by
    # extraction; only ever null until an admin explicitly crops it.
    image_url: str | None
    is_correct: bool
    order_index: int
    label: str | None


class OptionUpdate(BaseModel):
    # Deliberately no image_url field here — OptionResponse.image_url is a
    # presigned display URL, never safe to accept back from a client and
    # store as if it were the raw storage key. update_question preserves
    # each option's existing image_url itself (matched by order_index)
    # rather than trusting anything client-submitted for it; the crop-image
    # endpoint below is the only way this field is ever set.
    option_type: OptionTypeLiteral
    content: str
    is_correct: bool = False
    order_index: int
    label: str | None = None


class CropOptionImageRequest(BaseModel):
    # Pixel rect in the ORIGINAL, full-resolution source_page_image_url's
    # coordinate space — the frontend crop tool is responsible for
    # scaling from whatever size it displays the image at.
    x: int = Field(ge=0)
    y: int = Field(ge=0)
    width: int = Field(gt=0)
    height: int = Field(gt=0)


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


# --- Answer-key integrity review (remediation for scripts/question_bank_integrity_audit.py) ---
# The audit is read-only and never decides which side (stored key vs. AI
# explanation) is correct — it only flags disagreement. Resolving a flagged
# question is a human decision, recorded here, never an automated rewrite.
IntegrityReviewStatusLiteral = Literal["flagged", "resolved"]
IntegrityReviewResolutionLiteral = Literal["kept_stored", "corrected", "escalated"]


class IntegrityReviewInfo(BaseModel):
    status: IntegrityReviewStatusLiteral
    resolution: IntegrityReviewResolutionLiteral | None
    resolution_notes: str | None
    severity: Literal["CRITICAL", "MEDIUM", "LOW"]
    confidence: float | None
    stored_correct_option_id: str
    stored_correct_option_text: str
    explanation_detected_option_id: str | None
    explanation_detected_option_text: str | None
    reason: str | None
    source_paper: str | None
    issue_codes: list[str]
    flagged_at: str
    resolved_at: str | None
    resolved_by_id: str | None
    resolved_by_email: str | None


class IntegrityReviewResolveRequest(BaseModel):
    resolution: IntegrityReviewResolutionLiteral
    notes: str | None = None


class QuestionListItem(BaseModel):
    id: str
    upload_id: str | None
    source_page_number: int | None
    source_question_number: int | None
    # The printed number on the source paper — the deterministic anchor the
    # new pdf_ingest pipeline is built on (source_question_number is the old
    # vision pipeline's own provenance field and is null for pdf_ingest rows).
    question_number: int | None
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
    integrity_review_status: IntegrityReviewStatusLiteral | None
    integrity_review_severity: str | None
    verification_status: str
    verification_confidence: float | None
    is_retired: bool
    tags: list[str]
    created_at: datetime


class QuestionDetailResponse(BaseModel):
    id: str
    upload_id: str | None
    source_page_number: int | None
    source_question_number: int | None
    question_number: int | None
    question_type: QuestionTypeLiteral
    stem_text: str | None
    # Structured-question-content initiative, Phase 4. Distinct from
    # `structured_data` below: that field is the OLD Gemini-vision
    # extraction path's raw per-question blob (extra["structured_data"]);
    # this is the NEW canonical Question.structured_content column Phases
    # 1-3 built, populated for pdf_ingest/local_extraction-sourced
    # questions. Shown read-only in the editor — not yet an editable field.
    structured_content: dict[str, Any] | None = None
    # stem_text up to (not including) the content structured_content
    # already covers — the editor's read-only Preview uses this so it
    # doesn't repeat the same list/assertion/statement content twice. The
    # "Question text" textarea above it keeps binding to the real, full
    # stem_text — this is presentation-only and never the editable source.
    intro_text: str | None = None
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
    # The rendered SOLUTION-PDF page this question's worked solution is on
    # (pdf_ingest only — set by scripts/backfill_solution_page_images.py).
    # The editor shows it as the reference when an explanation needs a
    # manual fix; null for old vision-pipeline questions.
    solution_image_url: str | None = None
    # The auto-detected question figure students see (pdf_ingest/figures.py);
    # null when the question has none.
    figure_image_url: str | None = None
    validation_model: str | None
    validation_notes: ValidationNotes | None
    answer_key_model: str | None
    answer_key_notes: AnswerKeyNotes | None
    integrity_review: IntegrityReviewInfo | None
    verification_status: str
    verification_confidence: float | None
    verification_version: str | None
    verified_at: datetime | None
    is_retired: bool
    tags: list[str]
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
    # Admin-facing correction to the AI-generated explanation — e.g. as part
    # of resolving an answer-key integrity review flag. Merged into the
    # existing metadata.answer_key sub-object, not a standalone field.
    explanation: str | None = None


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
    skipped_not_verified: int
    # Passed all other gates but has no explanation stored — a student's
    # result page / mistake book would render it blank. Never auto-approved.
    skipped_no_explanation: int
    # Passed every other gate but its stored stem/options still look
    # corrupted (pdf_ingest/content_quality.py). Never auto-approved.
    skipped_content_corrupted: int = 0


class JobReconcileResponse(BaseModel):
    # How many "running" rows of each job type were found stale (no
    # progress within the configured threshold) and flipped to "paused".
    extraction_jobs: int
    classification_jobs: int
    validation_jobs: int
    answer_key_jobs: int
    unified_ai_jobs: int
    verification_jobs: int


class ConsentPendingItem(BaseModel):
    student_id: str
    student_name: str
    student_email: str
    date_of_birth: date | None
    parent_email: str | None
    status: Literal["pending", "verified", "rejected"]
    token_expires_at: datetime | None


class ConsentResendRequest(BaseModel):
    # Lets Admin set/correct the parent email while regenerating the link,
    # covering the case where the student hasn't self-reported one yet.
    parent_email: str | None = None


class ConsentResendResponse(BaseModel):
    verification_link: str
    parent_email: str | None
    expires_at: datetime


# --- AI Question Studio (Phase 5) ---


class GenerateQuestionDraftRequest(BaseModel):
    standard: str
    subject: str
    chapter: str
    difficulty: str
    topic: str | None = None


class GeneratedOptionPreview(BaseModel):
    content: str
    is_correct: bool


class GeneratedDraftPreview(BaseModel):
    """Not persisted — the admin edits this, then POSTs it (or an edited
    version of it) to /ai-question-studio/drafts to actually save it."""

    stem_text: str
    options: list[GeneratedOptionPreview]
    explanation: str
    difficulty: str
    model: str


class SaveQuestionDraftRequest(BaseModel):
    standard: str
    subject: str
    chapter: str
    difficulty: str
    topic: str | None = None
    stem_text: str
    options: list[GeneratedOptionPreview]
    explanation: str
    # Which model produced the content being saved, if any — None for a
    # fully hand-written draft (Studio doesn't require generating first).
    generated_by_model: str | None = None


# --- Question Bank (Phase 6) ---


class QuestionUsageResponse(BaseModel):
    test_count: int
    attempt_answer_count: int


class QuestionAnalyticsItem(BaseModel):
    id: str
    stem_text: str | None
    subject: str | None
    chapter: str | None
    difficulty: str | None
    times_served: int
    # None when nobody has answered it yet — never fabricated as 0.
    accuracy: float | None
    average_time_seconds: float | None
    # Top-27%/bottom-27% discrimination index (classic item-analysis
    # technique) — None below a minimum sample size (10 scored answers),
    # never guessed from too little data.
    discrimination: float | None


class ChapterCoverageItem(BaseModel):
    chapter_id: str
    chapter_name: str
    subject_name: str | None
    approved_question_count: int
    is_gap: bool
