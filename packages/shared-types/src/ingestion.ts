// Admin ingestion pipeline (Phase 2) — mirrors app/admin/schemas.py exactly.

export type UploadStatus = "uploaded" | "processing" | "extracted" | "failed";
// "paused": the worker went silent (crash/kill/redeploy) mid-run — detected
// by app/core/jobs.py's reconcile_stale_jobs, not set by the job itself.
// "cancelled": reserved for a future explicit stop-this-job action.
export type JobStatus = "queued" | "running" | "paused" | "succeeded" | "failed" | "cancelled";

export interface FailedPage {
  page_number: number;
  error: string;
  attempts: number;
}

export interface ExtractionJob {
  id: string;
  upload_id: string;
  status: JobStatus;
  pages_total: number | null;
  pages_done: number;
  pages_failed: number;
  failed_pages: FailedPage[];
  questions_extracted: number;
  quality_report: Record<string, unknown> | null;
  error_message: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}

export interface Upload {
  id: string;
  filename: string;
  file_size_bytes: number;
  page_count: number | null;
  status: UploadStatus;
  created_at: string;
  jobs: ExtractionJob[];
}

export interface FailedQuestion {
  question_id: string;
  error: string;
  attempts: number;
}

export interface ClassificationJobCreate {
  upload_id?: string | null;
}

export interface ClassificationJob {
  id: string;
  status: JobStatus;
  upload_id: string | null;
  questions_total: number | null;
  questions_done: number;
  questions_remaining: number;
  questions_failed: number;
  questions_retried: number;
  failed_questions: FailedQuestion[];
  error_message: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}

export interface ValidationJobCreate {
  upload_id?: string | null;
}

export interface ValidationJob {
  id: string;
  status: JobStatus;
  upload_id: string | null;
  questions_total: number | null;
  questions_done: number;
  questions_remaining: number;
  questions_failed: number;
  questions_retried: number;
  failed_questions: FailedQuestion[];
  error_message: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}

export interface AnswerKeyJobCreate {
  upload_id?: string | null;
}

export interface AnswerKeyJob {
  id: string;
  status: JobStatus;
  upload_id: string | null;
  questions_total: number | null;
  questions_done: number;
  questions_remaining: number;
  questions_failed: number;
  questions_retried: number;
  failed_questions: FailedQuestion[];
  error_message: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}

export interface UnifiedAIJobCreate {
  upload_id?: string | null;
}

export interface UnifiedAIJob {
  id: string;
  status: JobStatus;
  upload_id: string | null;
  questions_total: number | null;
  questions_done: number;
  questions_remaining: number;
  questions_failed: number;
  questions_retried: number;
  failed_questions: FailedQuestion[];
  error_message: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}

// New question-bank pipeline (question paper + answer key PDF pair) —
// mirrors QuestionPaperIngestionJobResponse in app/admin/schemas.py exactly.
export type AcademicStandard = "11th" | "12th" | "dropper";

export interface QuestionPaperIngestionReport {
  success: boolean;
  status: string;
  standard?: string;
  total_questions?: number;
  subjects?: string[];
  answers_mapped?: number;
  explanations_mapped?: number;
  duplicates?: number;
  needs_review?: number;
  errors?: string[];
}

// LOCAL_EXTRACTION_PIPELINE.md Phase 10 — the local (OCR-based) engine's
// per-page processing can genuinely partially succeed, which the shared
// JobStatus union (used by the old Gemini-pipeline job tables too) has no
// value for — a dedicated union, not an addition to JobStatus itself, since
// "partial" is only ever valid for this one job table's real Postgres enum
// (migration 0046).
export type QuestionPaperIngestionJobStatus = JobStatus | "partial";

export interface QuestionPaperIngestionJob {
  id: string;
  status: QuestionPaperIngestionJobStatus;
  test_paper_id: string;
  report: QuestionPaperIngestionReport | null;
  error_message: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  // Real per-page progress — only ever set by the local engine (see
  // app/ai_pipeline/pdf_ingest/ingestion_job_service.py); null for a run
  // through the original text-layer engine, which has no comparable
  // per-page stage boundary.
  pages_done: number | null;
  page_count: number | null;
  current_stage: string | null;
}

export interface BulkApproveRequest {
  confidence_threshold: number;
  upload_id?: string | null;
  dry_run: boolean;
}

export interface BulkApproveResponse {
  dry_run: boolean;
  count: number;
  sample_question_ids: string[];
  skipped_no_correct_option: number;
}
