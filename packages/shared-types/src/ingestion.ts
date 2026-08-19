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
