// Mirrors app/students/schemas.py exactly.
import type { AcademicStandard } from "./ingestion";

export interface StudentListItem {
  id: string;
  full_name: string;
  email: string;
  is_active: boolean;
  standard: AcademicStandard | null;
  batch_id: string | null;
  batch_name: string | null;
  plan_status: "none" | "pending" | "active" | "expired";
  plan_name: string | null;
  plan_expires_at: string | null;
  consent_status: "pending" | "verified" | "rejected" | null;
  created_at: string;
}

export interface StudentAttemptSummary {
  id: string;
  test_type: string;
  status: string;
  score: number | null;
  submitted_at: string | null;
}

export interface StudentDetailResponse extends StudentListItem {
  date_of_birth: string | null;
  is_minor: boolean | null;
  phone: string | null;
  phone_verified: boolean;
  total_attempts: number;
  submitted_attempts: number;
  average_score: number | null;
  last_attempt_at: string | null;
  recent_attempts: StudentAttemptSummary[];
}

export interface StudentUpdate {
  is_active?: boolean;
  batch_id?: string | null;
  clear_batch?: boolean;
}

export interface ResetPasswordResponse {
  reset_link: string;
}

export interface BulkAssignBatchRequest {
  student_ids: string[];
  batch_id?: string | null;
}

export interface BulkAssignBatchResponse {
  count: number;
}

export interface BatchCreate {
  name: string;
  standard?: AcademicStandard | null;
  code?: string | null;
  description?: string | null;
}

export interface BatchUpdate {
  name?: string;
  standard?: AcademicStandard | null;
  code?: string | null;
  description?: string | null;
  is_active?: boolean;
}

export interface BatchResponse {
  id: string;
  name: string;
  standard: AcademicStandard | null;
  code: string | null;
  description: string | null;
  is_active: boolean;
  student_count: number;
  created_at: string;
  updated_at: string;
}

// --- Subscriptions (Phase 9: manual admin overrides only) ---

export interface GrantSubscriptionRequest {
  plan_code: string;
  reason: string;
}

export interface ExtendSubscriptionRequest {
  days: number;
  reason: string;
}

export interface CancelSubscriptionRequest {
  reason: string;
}

export interface SubscriptionActionResponse {
  student_id: string;
  plan_status: "none" | "pending" | "active" | "expired";
  plan_name: string | null;
  plan_started_at: string | null;
  plan_expires_at: string | null;
}
