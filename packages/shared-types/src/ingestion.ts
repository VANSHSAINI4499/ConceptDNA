// Admin ingestion pipeline (Phase 2) — mirrors app/admin/schemas.py exactly.

export type UploadStatus = "uploaded" | "processing" | "extracted" | "failed";
export type JobStatus = "queued" | "running" | "succeeded" | "failed";

export interface FailedPage {
  page_number: number;
  error: string;
  attempts: number;
}

export interface ExtractionJob {
  id: string;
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
