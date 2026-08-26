import type {
  AnswerKeyJob,
  AttemptDetailResponse,
  AttemptReportResponse,
  AttemptResponse,
  AttemptResultResponse,
  BookmarkListResponse,
  BookmarkToggleRequest,
  BookmarkToggleResponse,
  BulkApproveResponse,
  BillingStatusResponse,
  ClassificationJob,
  CreateOrderResponse,
  CropOptionImageRequest,
  DemoAttemptResponse,
  PaymentResponse,
  PlanResponse,
  SubmitDemoAttemptRequest,
  ExtractionJob,
  AirPredictionResponse,
  IntegrityReviewResolveRequest,
  LearningDnaResponse,
  MilestoneProgressResponse,
  MilestoneStartResponse,
  MistakeBookResponse,
  PaginatedQuestions,
  RecoveryMissionsResponse,
  QuestionDetailResponse,
  QuestionOption,
  QuestionListFilters,
  QuestionRejectRequest,
  QuestionUpdate,
  StudentAnalyticsResponse,
  SubmitAnswerRequest,
  TestCreateRequest,
  TestDetailResponse,
  TestResponse,
  UnifiedAIJob,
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
  consent_parent_email: string | null;
  target_exam_year: number | null;
  theme_preference: "standard" | "high-contrast" | null;
  font_size_preference: "standard" | "large" | null;
  phone: string | null;
  phone_verified: boolean;
  phone_verified_at: string | null;
  plan_status: "none" | "pending" | "active" | "expired";
  plan_expires_at: string | null;
}

// Idempotent: safe to call again on an existing profile (e.g. a returning
// user whose email confirmation happened out-of-band).
export async function completeSignup(
  accessToken: string,
  payload: { full_name: string; date_of_birth: string; parent_email?: string },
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

export async function updatePreferences(
  accessToken: string,
  payload: {
    target_exam_year?: number | null;
    theme_preference?: "standard" | "high-contrast" | null;
    font_size_preference?: "standard" | "large" | null;
  },
): Promise<ProfileResponse> {
  const res = await fetch(`${API_BASE_URL}/auth/preferences`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(payload),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Phone verification (MSG91 OTP Widget) ---

// access-token comes from the MSG91 widget's success callback — never an
// OTP digit itself. The server independently re-verifies it against MSG91
// before phone_verified is ever set; a client can't fake this.
export async function verifyPhone(
  accessToken: string,
  phone: string,
  widgetAccessToken: string,
): Promise<ProfileResponse> {
  const res = await fetch(`${API_BASE_URL}/auth/phone/verify`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify({ phone, access_token: widgetAccessToken }),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// Entering a new number clears verification server-side immediately — the
// student must go through verifyPhone() again for it.
export async function changePhone(accessToken: string, phone: string): Promise<ProfileResponse> {
  const res = await fetch(`${API_BASE_URL}/auth/phone`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify({ phone }),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Parental consent gate ---

// Retroactive path for minor accounts created before parent_email was
// captured at signup.
export async function submitParentEmail(accessToken: string, parentEmail: string): Promise<ProfileResponse> {
  const res = await fetch(`${API_BASE_URL}/auth/consent/parent-email`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify({ parent_email: parentEmail }),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export interface ConsentInfo {
  student_name: string;
  student_email: string;
}

// Public — no login (the parent has no account).
export async function getConsentInfo(token: string): Promise<ConsentInfo> {
  const url = new URL(`${API_BASE_URL}/auth/consent-info`);
  url.searchParams.set("token", token);
  const res = await fetch(url, { cache: "no-store" });
  if (!res.ok) return parseError(res);
  return res.json();
}

export interface VerifyConsentResult {
  status: "verified";
  student_name: string;
}

// Public — no login. Explicit POST triggered by a button click, not a bare
// GET on the emailed link, so a link scanner/prefetch can't trigger it.
export async function verifyConsent(token: string): Promise<VerifyConsentResult> {
  const res = await fetch(`${API_BASE_URL}/auth/verify-consent`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token }),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export interface ConsentPendingItem {
  student_id: string;
  student_name: string;
  student_email: string;
  date_of_birth: string | null;
  parent_email: string | null;
  status: "pending" | "verified" | "rejected";
  token_expires_at: string | null;
}

export async function listPendingConsent(accessToken: string): Promise<ConsentPendingItem[]> {
  const res = await fetch(`${API_BASE_URL}/admin/consent/pending`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export interface ConsentResendResult {
  verification_link: string;
  parent_email: string | null;
  expires_at: string;
}

export async function resendConsentLink(
  accessToken: string,
  studentId: string,
  parentEmail?: string,
): Promise<ConsentResendResult> {
  const res = await fetch(`${API_BASE_URL}/admin/consent/${studentId}/resend`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify({ parent_email: parentEmail ?? null }),
  });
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

export async function listFailedJobs(accessToken: string): Promise<ExtractionJob[]> {
  const res = await fetch(`${API_BASE_URL}/admin/jobs/failed`, {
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

// fetch() has no cross-browser-reliable way to report upload progress for a
// request body — XMLHttpRequest's upload.onprogress is the well-established
// way to get real byte-level progress, so this one deliberately doesn't use
// the fetch-based helpers above.
export function createUploadWithProgress(
  accessToken: string,
  file: File,
  onProgress: (fraction: number) => void,
): Promise<Upload> {
  return new Promise((resolve, reject) => {
    const formData = new FormData();
    formData.append("file", file);

    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE_URL}/admin/uploads`);
    xhr.setRequestHeader("Authorization", `Bearer ${accessToken}`);

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(event.loaded / event.total);
    };

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(JSON.parse(xhr.responseText));
        return;
      }
      let message = "Upload could not be completed.";
      try {
        message = JSON.parse(xhr.responseText)?.message ?? message;
      } catch {
        // response wasn't JSON — fall back to the default message
      }
      reject(new ApiError(message));
    };
    xhr.onerror = () => reject(new ApiError("Network error during upload."));

    xhr.send(formData);
  });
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

// --- Admin: answer key generation ---

export async function createAnswerKeyJob(accessToken: string, uploadId?: string): Promise<AnswerKeyJob> {
  const res = await fetch(`${API_BASE_URL}/admin/answer-key-jobs`, {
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

export async function listAnswerKeyJobs(accessToken: string, uploadId?: string): Promise<AnswerKeyJob[]> {
  const url = new URL(`${API_BASE_URL}/admin/answer-key-jobs`);
  if (uploadId) url.searchParams.set("upload_id", uploadId);
  const res = await fetch(url, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function getAnswerKeyJob(accessToken: string, jobId: string): Promise<AnswerKeyJob> {
  const res = await fetch(`${API_BASE_URL}/admin/answer-key-jobs/${jobId}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Admin: unified AI processing ---

export async function createUnifiedJob(accessToken: string, uploadId?: string): Promise<UnifiedAIJob> {
  const res = await fetch(`${API_BASE_URL}/admin/unified-jobs`, {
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

export async function listUnifiedJobs(accessToken: string, uploadId?: string): Promise<UnifiedAIJob[]> {
  const url = new URL(`${API_BASE_URL}/admin/unified-jobs`);
  if (uploadId) url.searchParams.set("upload_id", uploadId);
  const res = await fetch(url, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function getUnifiedJob(accessToken: string, jobId: string): Promise<UnifiedAIJob> {
  const res = await fetch(`${API_BASE_URL}/admin/unified-jobs/${jobId}`, {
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

// Powers Previous/Next on the question detail page: walks the same
// filtered+sorted list the review queue itself shows (ignoring the queue's
// own 20-per-page UI chunking — that's a display concern, not a sequence
// boundary) to find which question comes before/after the current one.
// Bounded to 10 pages (1,000 questions) of API calls so a pathological
// filter can't spin forever; comfortably covers this project's real scale
// (the baseline dataset is 180 questions).
const NEIGHBOR_SCAN_MAX_PAGES = 10;
const NEIGHBOR_SCAN_PAGE_SIZE = 100;

export async function findQuestionNeighbors(
  accessToken: string,
  questionId: string,
  filters: QuestionListFilters = {},
): Promise<{ prevId: string | null; nextId: string | null; index: number; total: number }> {
  let page = 1;
  let total = Infinity;
  const ids: string[] = [];

  while (ids.length < total && page <= NEIGHBOR_SCAN_MAX_PAGES) {
    const res = await listQuestions(accessToken, { ...filters, page, page_size: NEIGHBOR_SCAN_PAGE_SIZE });
    total = res.total;
    ids.push(...res.items.map((q) => q.id));
    page += 1;
  }

  const index = ids.indexOf(questionId);
  return {
    prevId: index > 0 ? ids[index - 1] : null,
    nextId: index !== -1 && index < ids.length - 1 ? ids[index + 1] : null,
    index,
    total,
  };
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

export async function cropOptionImage(
  accessToken: string,
  questionId: string,
  optionId: string,
  rect: CropOptionImageRequest,
): Promise<QuestionOption> {
  const res = await fetch(`${API_BASE_URL}/admin/questions/${questionId}/options/${optionId}/crop-image`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(rect),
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

// Records an Admin's decision on a question flagged by
// scripts/question_bank_integrity_audit.py (stored key vs. explanation
// disagreement) — never an automated rewrite. For resolution="corrected",
// call updateQuestion first to flip is_correct on the right option.
export async function resolveIntegrityReview(
  accessToken: string,
  questionId: string,
  body: IntegrityReviewResolveRequest,
): Promise<QuestionDetailResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/questions/${questionId}/integrity-review/resolve`, {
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

export async function bulkApproveQuestions(
  accessToken: string,
  confidenceThreshold: number,
  dryRun: boolean,
  uploadId?: string,
): Promise<BulkApproveResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/questions/bulk-approve`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify({
      confidence_threshold: confidenceThreshold,
      upload_id: uploadId ?? null,
      dry_run: dryRun,
    }),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Student: Test Engine (Phase 4) ---

export async function createTest(accessToken: string, body: TestCreateRequest): Promise<TestDetailResponse> {
  const res = await fetch(`${API_BASE_URL}/tests`, {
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

export async function getTest(accessToken: string, testId: string): Promise<TestDetailResponse> {
  const res = await fetch(`${API_BASE_URL}/tests/${testId}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function startAttempt(accessToken: string, testId: string): Promise<AttemptResponse> {
  const res = await fetch(`${API_BASE_URL}/tests/${testId}/start`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function submitAnswer(
  accessToken: string,
  attemptId: string,
  body: SubmitAnswerRequest,
): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/attempts/${attemptId}/answers`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
}

export async function submitAttempt(accessToken: string, attemptId: string): Promise<AttemptResultResponse> {
  const res = await fetch(`${API_BASE_URL}/attempts/${attemptId}/submit`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function getAttempt(accessToken: string, attemptId: string): Promise<AttemptDetailResponse> {
  const res = await fetch(`${API_BASE_URL}/attempts/${attemptId}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// Phase 8: the persisted per-attempt performance report — never
// recomputed client-side, just read back exactly as finalize_attempt
// generated it at submit time.
export async function getAttemptReport(accessToken: string, attemptId: string): Promise<AttemptReportResponse> {
  const res = await fetch(`${API_BASE_URL}/attempts/${attemptId}/report`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// Phase 9: same persisted report, rendered server-side to PDF. A plain
// <a href> can't carry the Authorization header this needs, so callers
// fetch the blob here and trigger the browser download themselves.
export interface DownloadedFile {
  blob: Blob;
  filename: string;
}

export async function downloadAttemptReportPdf(accessToken: string, attemptId: string): Promise<DownloadedFile> {
  const res = await fetch(`${API_BASE_URL}/attempts/${attemptId}/report/pdf`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!res.ok) return parseError(res);
  const blob = await res.blob();
  const disposition = res.headers.get("Content-Disposition") ?? "";
  const match = /filename="([^"]+)"/.exec(disposition);
  return { blob, filename: match?.[1] ?? `conceptdna-report-${attemptId}.pdf` };
}

export async function listTests(
  accessToken: string,
  params?: { test_type?: string; status?: string },
): Promise<TestResponse[]> {
  const url = new URL(`${API_BASE_URL}/tests`);
  if (params?.test_type) url.searchParams.set("test_type", params.test_type);
  if (params?.status) url.searchParams.set("status", params.status);
  const res = await fetch(url, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function getStudentAnalytics(accessToken: string): Promise<StudentAnalyticsResponse> {
  const res = await fetch(`${API_BASE_URL}/analytics/summary`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function getLearningDna(accessToken: string): Promise<LearningDnaResponse> {
  const res = await fetch(`${API_BASE_URL}/analytics/learning-dna`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function getAirPrediction(accessToken: string): Promise<AirPredictionResponse> {
  const res = await fetch(`${API_BASE_URL}/analytics/air-prediction`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// Aggregated across all of the student's submitted attempts (not scoped to
// one test/session) — a read view over already-persisted attempt-answer
// data, never a client-side recomputation from test-result data.
export async function getMistakeBook(accessToken: string): Promise<MistakeBookResponse> {
  const res = await fetch(`${API_BASE_URL}/mistakes`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Bookmarks (phases_of_question.md Phase 2/3) ---

// Toggle: creates the bookmark if it doesn't exist yet, removes it if it
// does — the server is the sole authority on the resulting state
// (response.bookmarked), never assumed from what the caller just clicked.
export async function toggleBookmark(
  accessToken: string,
  body: BookmarkToggleRequest,
): Promise<BookmarkToggleResponse> {
  const res = await fetch(`${API_BASE_URL}/bookmarks/toggle`, {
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

export async function getBookmarks(accessToken: string): Promise<BookmarkListResponse> {
  const res = await fetch(`${API_BASE_URL}/bookmarks`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Milestones (phases_of_question.md Phase 4/5) ---

// Real, server-computed unlock/clear state — never a client-side guess at
// which milestone is unlocked (app/milestones/service.py's
// compute_milestone_progress is the sole authority).
export async function getMilestoneProgress(accessToken: string): Promise<MilestoneProgressResponse> {
  const res = await fetch(`${API_BASE_URL}/milestones`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// Rejected server-side (403 milestone_locked) if this milestone isn't
// actually unlocked for the student — see app/milestones/router.py.
export async function startMilestone(accessToken: string, sequenceOrder: number): Promise<MilestoneStartResponse> {
  const res = await fetch(`${API_BASE_URL}/milestones/${sequenceOrder}/start`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function getRecoveryMissions(accessToken: string): Promise<RecoveryMissionsResponse> {
  const res = await fetch(`${API_BASE_URL}/recovery/missions`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Public demo test (Phase 2) — no auth, matches /demo being reachable
// with no session (see apps/web/src/app/demo/page.tsx).

export async function createDemoAttempt(name: string): Promise<DemoAttemptResponse> {
  const res = await fetch(`${API_BASE_URL}/demo/attempts`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name }),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function getDemoAttempt(attemptId: string): Promise<DemoAttemptResponse> {
  const res = await fetch(`${API_BASE_URL}/demo/attempts/${attemptId}`, { cache: "no-store" });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function submitDemoAttempt(
  attemptId: string,
  body: SubmitDemoAttemptRequest,
): Promise<DemoAttemptResponse> {
  const res = await fetch(`${API_BASE_URL}/demo/attempts/${attemptId}/submit`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Billing (Phase 3) ---

// Public — pricing is marketing content shown before signup/login.
export async function listPlans(): Promise<PlanResponse[]> {
  const res = await fetch(`${API_BASE_URL}/billing/plans`, { cache: "no-store" });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function createOrder(accessToken: string, planCode: string): Promise<CreateOrderResponse> {
  const res = await fetch(`${API_BASE_URL}/billing/orders`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify({ plan_code: planCode }),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// The single source of truth for "is this student currently active" —
// never inferred from a payment-gateway browser callback.
export async function getBillingStatus(accessToken: string): Promise<BillingStatusResponse> {
  const res = await fetch(`${API_BASE_URL}/billing/status`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function listPayments(accessToken: string): Promise<PaymentResponse[]> {
  const res = await fetch(`${API_BASE_URL}/billing/payments`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}
