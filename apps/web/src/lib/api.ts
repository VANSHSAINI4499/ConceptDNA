import type {
  ClassificationJob,
  ExtractionJob,
  PaginatedQuestions,
  QuestionDetailResponse,
  QuestionListFilters,
  QuestionRejectRequest,
  QuestionUpdate,
  Upload,
  ValidationJob,
} from "@conceptdna/shared-types";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  code?: string;
  field?: string | null;

  constructor(message: string, code?: string, field?: string | null) {
    super(message);
    this.code = code;
    this.field = field;
  }
}

async function parseError(res: Response): Promise<never> {
  const body = await res.json().catch(() => null);
  throw new ApiError(body?.message ?? "Something went wrong. Please try again.", body?.code, body?.field);
}

export interface ProfileResponse {
  id: string;
  email: string;
  full_name: string;
  role: "student" | "admin";
  date_of_birth: string;
  is_minor: boolean;
  created_at: string;
  consent_status: "pending" | "verified" | "rejected" | null;
}

// Idempotent: safe to call again on an existing profile (e.g. a returning
// user whose email confirmation happened out-of-band).
export async function completeSignup(
  accessToken: string,
  payload: { full_name: string; date_of_birth: string },
): Promise<ProfileResponse> {
  const res = await fetch(`${API_BASE_URL}/auth/complete-signup`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(payload),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function getMe(accessToken: string): Promise<ProfileResponse> {
  const res = await fetch(`${API_BASE_URL}/auth/me`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// Returns null instead of throwing on a 404 — the one expected case being a
// Student whose email confirmation happened after signup (see signup/page.tsx).
export async function getMeOrNull(accessToken: string): Promise<ProfileResponse | null> {
  const res = await fetch(`${API_BASE_URL}/auth/me`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (res.status === 404) return null;
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Admin: uploads & extraction (Phase 2) ---

export async function listUploads(accessToken: string): Promise<Upload[]> {
  const res = await fetch(`${API_BASE_URL}/admin/uploads`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function getUpload(accessToken: string, uploadId: string): Promise<Upload> {
  const res = await fetch(`${API_BASE_URL}/admin/uploads/${uploadId}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function createUpload(accessToken: string, file: File): Promise<Upload> {
  const formData = new FormData();
  formData.append("file", file);
  const res = await fetch(`${API_BASE_URL}/admin/uploads`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
    body: formData,
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function listFailedExtractionJobs(accessToken: string): Promise<ExtractionJob[]> {
  const res = await fetch(`${API_BASE_URL}/admin/jobs/failed`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Admin: classification (Phase 2) ---

export async function createClassificationJob(
  accessToken: string,
  uploadId?: string,
): Promise<ClassificationJob> {
  const res = await fetch(`${API_BASE_URL}/admin/classification-jobs`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify({ upload_id: uploadId ?? null }),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function listClassificationJobs(
  accessToken: string,
  uploadId?: string,
): Promise<ClassificationJob[]> {
  const url = new URL(`${API_BASE_URL}/admin/classification-jobs`);
  if (uploadId) url.searchParams.set("upload_id", uploadId);
  const res = await fetch(url, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function getClassificationJob(accessToken: string, jobId: string): Promise<ClassificationJob> {
  const res = await fetch(`${API_BASE_URL}/admin/classification-jobs/${jobId}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Admin: validation (Phase 2, brought forward) ---

export async function createValidationJob(accessToken: string, uploadId?: string): Promise<ValidationJob> {
  const res = await fetch(`${API_BASE_URL}/admin/validation-jobs`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify({ upload_id: uploadId ?? null }),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function listValidationJobs(accessToken: string, uploadId?: string): Promise<ValidationJob[]> {
  const url = new URL(`${API_BASE_URL}/admin/validation-jobs`);
  if (uploadId) url.searchParams.set("upload_id", uploadId);
  const res = await fetch(url, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function getValidationJob(accessToken: string, jobId: string): Promise<ValidationJob> {
  const res = await fetch(`${API_BASE_URL}/admin/validation-jobs/${jobId}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Admin: question review (Phase 3, brought forward) ---

export async function listQuestions(
  accessToken: string,
  filters: QuestionListFilters = {},
): Promise<PaginatedQuestions> {
  const url = new URL(`${API_BASE_URL}/admin/questions`);
  for (const [key, value] of Object.entries(filters)) {
    if (value !== undefined && value !== null && value !== "") {
      url.searchParams.set(key, String(value));
    }
  }
  const res = await fetch(url, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function getQuestion(accessToken: string, questionId: string): Promise<QuestionDetailResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/questions/${questionId}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function updateQuestion(
  accessToken: string,
  questionId: string,
  body: QuestionUpdate,
): Promise<QuestionDetailResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/questions/${questionId}`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function approveQuestion(
  accessToken: string,
  questionId: string,
): Promise<QuestionDetailResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/questions/${questionId}/approve`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function rejectQuestion(
  accessToken: string,
  questionId: string,
  body: QuestionRejectRequest = {},
): Promise<QuestionDetailResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/questions/${questionId}/reject`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}
