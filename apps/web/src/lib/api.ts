import type {
  AnswerKeyJob,
  AssignTemplateRequest,
  AssignTemplateResponse,
  AttemptDetailResponse,
  ChapterCoverageItem,
  DashboardSummary,
  PlatformAnalytics,
  LiveAttemptItem,
  TemplateAnalyticsItem,
  TemplateAssignmentItem,
  TestTemplateCreate,
  TestTemplateResponse,
  TestTemplateUpdate,
  GenerateQuestionDraftRequest,
  GeneratedDraftPreview,
  QuestionAnalyticsItem,
  QuestionUsageResponse,
  SaveQuestionDraftRequest,
  AdaptiveEngineConfigCreate,
  AdaptiveEngineConfigResponse,
  AdminInviteResponse,
  AdminPaymentResponse,
  AdminResetPasswordResponse,
  AdminUserListItem,
  AdminUserUpdate,
  AnnouncementCreate,
  AnnouncementResponse,
  AnnouncementUpdate,
  AuditLogItem,
  BatchCreate,
  BatchResponse,
  BatchUpdate,
  BulkAssignBatchRequest,
  BulkAssignBatchResponse,
  CancelSubscriptionRequest,
  CouponCreate,
  CouponRedemptionItem,
  CouponResponse,
  CouponUpdate,
  CreateTicketRequest,
  ExtendSubscriptionRequest,
  GenerateAnalysisRequest,
  GrantSubscriptionRequest,
  InviteAdminRequest,
  MyPermissionsResponse,
  NotificationDetail,
  NotificationListItem,
  NotificationTemplateCreate,
  NotificationTemplateResponse,
  NotificationTemplateUpdate,
  PermissionMatrixResponse,
  PinRecommendationRequest,
  PlatformSettingsResponse,
  PlatformSettingsUpdate,
  PublicSettingsResponse,
  RecommendationPinResponse,
  RefundPaymentRequest,
  ReplyRequest,
  ResetPasswordResponse,
  SendNotificationRequest,
  SetGrantRequest,
  SimulateRequest,
  SimulateResponse,
  StudentAiAnalysisDetail,
  StudentAiAnalysisListItem,
  StudentAnnouncementItem,
  StudentNotificationItem,
  StudentRecommendationsResponse,
  StudentDetailResponse,
  StudentListItem,
  StudentUpdate,
  SubscriptionActionResponse,
  SystemHealthResponse,
  TicketDetail,
  TicketListItem,
  UpdateTicketRequest,
  AttemptReportResponse,
  AttemptResponse,
  AttemptResultResponse,
  BookmarkListResponse,
  BookmarkToggleRequest,
  BookmarkToggleResponse,
  BulkApproveResponse,
  BillingStatusResponse,
  ChapterCreate,
  ChapterResponse,
  ChapterUpdate,
  ClassificationJob,
  CreateOrderResponse,
  CropOptionImageRequest,
  DemoAttemptResponse,
  Page,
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
  QuestionPaperExtractionEngine,
  QuestionPaperIngestionJob,
  QuestionRejectRequest,
  QuestionUpdate,
  StudentAnalyticsResponse,
  StudyMaterialResponse,
  StudyMaterialUpdate,
  SubjectCreate,
  SubjectResponse,
  SubjectUpdate,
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
  reasons?: string[];

  constructor(message: string, code?: string, field?: string | null, reasons?: string[]) {
    super(message);
    this.code = code;
    this.field = field;
    this.reasons = reasons;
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

// Question paper + answer key pair (the newer ingestion pipeline —
// distinct from createUpload above, which only takes a single PDF and
// doesn't do answer-key pairing). Same XHR-for-progress reasoning as
// createUploadWithProgress: fetch() can't report upload byte progress.
export function createQuestionPaperIngestionWithProgress(
  accessToken: string,
  questionPdf: File,
  solutionPdf: File,
  standard: string,
  onProgress: (fraction: number) => void,
  engine?: QuestionPaperExtractionEngine,
): Promise<QuestionPaperIngestionJob> {
  return new Promise((resolve, reject) => {
    const formData = new FormData();
    formData.append("question_pdf", questionPdf);
    formData.append("solution_pdf", solutionPdf);
    formData.append("standard", standard);
    if (engine) formData.append("engine", engine);

    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE_URL}/admin/question-papers`);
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
      let code: string | undefined;
      let field: string | null | undefined;
      let reasons: string[] | undefined;
      try {
        const body = JSON.parse(xhr.responseText);
        message = body?.message ?? message;
        code = body?.code;
        field = body?.field;
        reasons = body?.reasons;
      } catch {
        // response wasn't JSON — fall back to the default message
      }
      reject(new ApiError(message, code, field, reasons));
    };
    xhr.onerror = () => reject(new ApiError("Network error during upload."));

    xhr.send(formData);
  });
}

export async function listQuestionPaperIngestionJobs(accessToken: string): Promise<QuestionPaperIngestionJob[]> {
  const res = await fetch(`${API_BASE_URL}/admin/question-papers`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function getQuestionPaperIngestionJob(
  accessToken: string,
  jobId: string,
): Promise<QuestionPaperIngestionJob> {
  const res = await fetch(`${API_BASE_URL}/admin/question-papers/${jobId}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function retryQuestionPaperIngestion(
  accessToken: string,
  jobId: string,
  engine?: QuestionPaperExtractionEngine,
): Promise<QuestionPaperIngestionJob> {
  const url = new URL(`${API_BASE_URL}/admin/question-papers/${jobId}/retry`);
  if (engine) url.searchParams.set("engine", engine);
  const res = await fetch(url, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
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

// Moves an AI Question Studio question from extracted/draft into the real
// pending_review queue (see app/admin/router.py's submit_question_for_review).
export async function submitQuestionForReview(
  accessToken: string,
  questionId: string,
): Promise<QuestionDetailResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/questions/${questionId}/submit-for-review`, {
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

export async function createOrder(
  accessToken: string,
  planCode: string,
  couponCode?: string,
): Promise<CreateOrderResponse> {
  const res = await fetch(`${API_BASE_URL}/billing/orders`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify({ plan_code: planCode, coupon_code: couponCode || null }),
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

// --- Admin: Payments (Phase 9) — cross-student visibility + manual
// refund-marking only, never a live gateway call. ---

export async function adminListPayments(
  accessToken: string,
  params?: { status?: string; student_id?: string; page?: number; page_size?: number },
): Promise<Page<AdminPaymentResponse>> {
  const url = new URL(`${API_BASE_URL}/admin/payments`);
  if (params?.status) url.searchParams.set("status", params.status);
  if (params?.student_id) url.searchParams.set("student_id", params.student_id);
  if (params?.page) url.searchParams.set("page", String(params.page));
  if (params?.page_size) url.searchParams.set("page_size", String(params.page_size));
  const res = await fetch(url, { headers: { Authorization: `Bearer ${accessToken}` }, cache: "no-store" });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function refundPayment(
  accessToken: string,
  paymentId: string,
  body: RefundPaymentRequest,
): Promise<AdminPaymentResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/payments/${paymentId}/refund`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Admin: Subscriptions (Phase 9) — manual grant/extend/cancel, never a
// substitute for the real checkout/webhook flow. ---

export async function grantSubscription(
  accessToken: string,
  studentId: string,
  body: GrantSubscriptionRequest,
): Promise<SubscriptionActionResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/students/${studentId}/subscription/grant`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function extendSubscription(
  accessToken: string,
  studentId: string,
  body: ExtendSubscriptionRequest,
): Promise<SubscriptionActionResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/students/${studentId}/subscription/extend`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function cancelSubscription(
  accessToken: string,
  studentId: string,
  body: CancelSubscriptionRequest,
): Promise<SubscriptionActionResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/students/${studentId}/subscription/cancel`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Admin: Coupons (Phase 9) ---

export async function listCoupons(
  accessToken: string,
  params?: { is_active?: boolean; page?: number; page_size?: number },
): Promise<Page<CouponResponse>> {
  const url = new URL(`${API_BASE_URL}/admin/coupons`);
  if (params?.is_active !== undefined) url.searchParams.set("is_active", String(params.is_active));
  if (params?.page) url.searchParams.set("page", String(params.page));
  if (params?.page_size) url.searchParams.set("page_size", String(params.page_size));
  const res = await fetch(url, { headers: { Authorization: `Bearer ${accessToken}` }, cache: "no-store" });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function createCoupon(accessToken: string, body: CouponCreate): Promise<CouponResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/coupons`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function updateCoupon(
  accessToken: string,
  couponId: string,
  body: CouponUpdate,
): Promise<CouponResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/coupons/${couponId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function listCouponRedemptions(
  accessToken: string,
  couponId: string,
  params?: { page?: number; page_size?: number },
): Promise<Page<CouponRedemptionItem>> {
  const url = new URL(`${API_BASE_URL}/admin/coupons/${couponId}/redemptions`);
  if (params?.page) url.searchParams.set("page", String(params.page));
  if (params?.page_size) url.searchParams.set("page_size", String(params.page_size));
  const res = await fetch(url, { headers: { Authorization: `Bearer ${accessToken}` }, cache: "no-store" });
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Admin: content taxonomy (Phase 3) ---

export async function listSubjects(
  accessToken: string,
  params?: { standard?: string; is_active?: boolean; page?: number; page_size?: number },
): Promise<Page<SubjectResponse>> {
  const url = new URL(`${API_BASE_URL}/admin/subjects`);
  if (params?.standard) url.searchParams.set("standard", params.standard);
  if (params?.is_active !== undefined) url.searchParams.set("is_active", String(params.is_active));
  if (params?.page) url.searchParams.set("page", String(params.page));
  if (params?.page_size) url.searchParams.set("page_size", String(params.page_size));
  const res = await fetch(url, { headers: { Authorization: `Bearer ${accessToken}` }, cache: "no-store" });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function createSubject(accessToken: string, body: SubjectCreate): Promise<SubjectResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/subjects`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function updateSubject(
  accessToken: string,
  subjectId: string,
  body: SubjectUpdate,
): Promise<SubjectResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/subjects/${subjectId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// Soft-disable, not a real delete — see app/content/router.py's deactivate_subject.
export async function deactivateSubject(accessToken: string, subjectId: string): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/admin/subjects/${subjectId}`, {
    method: "DELETE",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!res.ok) return parseError(res);
}

export async function listChapters(
  accessToken: string,
  params?: { subject_id?: string; is_active?: boolean; page?: number; page_size?: number },
): Promise<Page<ChapterResponse>> {
  const url = new URL(`${API_BASE_URL}/admin/chapters`);
  if (params?.subject_id) url.searchParams.set("subject_id", params.subject_id);
  if (params?.is_active !== undefined) url.searchParams.set("is_active", String(params.is_active));
  if (params?.page) url.searchParams.set("page", String(params.page));
  if (params?.page_size) url.searchParams.set("page_size", String(params.page_size));
  const res = await fetch(url, { headers: { Authorization: `Bearer ${accessToken}` }, cache: "no-store" });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function createChapter(accessToken: string, body: ChapterCreate): Promise<ChapterResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/chapters`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function updateChapter(
  accessToken: string,
  chapterId: string,
  body: ChapterUpdate,
): Promise<ChapterResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/chapters/${chapterId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function deactivateChapter(accessToken: string, chapterId: string): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/admin/chapters/${chapterId}`, {
    method: "DELETE",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!res.ok) return parseError(res);
}

export async function listStudyMaterial(
  accessToken: string,
  params?: { subject_id?: string; chapter_id?: string; material_type?: string; is_published?: boolean },
): Promise<Page<StudyMaterialResponse>> {
  const url = new URL(`${API_BASE_URL}/admin/study-material`);
  if (params?.subject_id) url.searchParams.set("subject_id", params.subject_id);
  if (params?.chapter_id) url.searchParams.set("chapter_id", params.chapter_id);
  if (params?.material_type) url.searchParams.set("material_type", params.material_type);
  if (params?.is_published !== undefined) url.searchParams.set("is_published", String(params.is_published));
  const res = await fetch(url, { headers: { Authorization: `Bearer ${accessToken}` }, cache: "no-store" });
  if (!res.ok) return parseError(res);
  return res.json();
}

// Multipart form — matches createUpload's convention, except material_type
// "video" sends external_url instead of a file (see app/content/router.py).
export async function createStudyMaterial(
  accessToken: string,
  body: {
    subject_id: string;
    chapter_id?: string | null;
    title: string;
    material_type: string;
    external_url?: string;
    file?: File;
  },
): Promise<StudyMaterialResponse> {
  const formData = new FormData();
  formData.append("subject_id", body.subject_id);
  formData.append("title", body.title);
  formData.append("material_type", body.material_type);
  if (body.chapter_id) formData.append("chapter_id", body.chapter_id);
  if (body.external_url) formData.append("external_url", body.external_url);
  if (body.file) formData.append("file", body.file);

  const res = await fetch(`${API_BASE_URL}/admin/study-material`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
    body: formData,
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function updateStudyMaterial(
  accessToken: string,
  materialId: string,
  body: StudyMaterialUpdate,
): Promise<StudyMaterialResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/study-material/${materialId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function unpublishStudyMaterial(accessToken: string, materialId: string): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/admin/study-material/${materialId}`, {
    method: "DELETE",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!res.ok) return parseError(res);
}

// --- Admin: students & batches (Phase 4) ---

export async function listStudents(
  accessToken: string,
  params?: { search?: string; is_active?: boolean; batch_id?: string; plan_status?: string; page?: number; page_size?: number },
): Promise<Page<StudentListItem>> {
  const url = new URL(`${API_BASE_URL}/admin/students`);
  if (params?.search) url.searchParams.set("search", params.search);
  if (params?.is_active !== undefined) url.searchParams.set("is_active", String(params.is_active));
  if (params?.batch_id) url.searchParams.set("batch_id", params.batch_id);
  if (params?.plan_status) url.searchParams.set("plan_status", params.plan_status);
  if (params?.page) url.searchParams.set("page", String(params.page));
  if (params?.page_size) url.searchParams.set("page_size", String(params.page_size));
  const res = await fetch(url, { headers: { Authorization: `Bearer ${accessToken}` }, cache: "no-store" });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function getStudent(accessToken: string, studentId: string): Promise<StudentDetailResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/students/${studentId}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function updateStudent(
  accessToken: string,
  studentId: string,
  body: StudentUpdate,
): Promise<StudentListItem> {
  const res = await fetch(`${API_BASE_URL}/admin/students/${studentId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function resetStudentPassword(accessToken: string, studentId: string): Promise<ResetPasswordResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/students/${studentId}/reset-password`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function bulkAssignBatch(
  accessToken: string,
  body: BulkAssignBatchRequest,
): Promise<BulkAssignBatchResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/students/bulk-assign-batch`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function listBatches(
  accessToken: string,
  params?: { is_active?: boolean; page?: number; page_size?: number },
): Promise<Page<BatchResponse>> {
  const url = new URL(`${API_BASE_URL}/admin/batches`);
  if (params?.is_active !== undefined) url.searchParams.set("is_active", String(params.is_active));
  if (params?.page) url.searchParams.set("page", String(params.page));
  if (params?.page_size) url.searchParams.set("page_size", String(params.page_size));
  const res = await fetch(url, { headers: { Authorization: `Bearer ${accessToken}` }, cache: "no-store" });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function createBatch(accessToken: string, body: BatchCreate): Promise<BatchResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/batches`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function updateBatch(accessToken: string, batchId: string, body: BatchUpdate): Promise<BatchResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/batches/${batchId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function deactivateBatch(accessToken: string, batchId: string): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/admin/batches/${batchId}`, {
    method: "DELETE",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!res.ok) return parseError(res);
}

// --- Admin: AI Question Studio (Phase 5) ---

export async function generateQuestionDraft(
  accessToken: string,
  body: GenerateQuestionDraftRequest,
): Promise<GeneratedDraftPreview> {
  const res = await fetch(`${API_BASE_URL}/admin/ai-question-studio/generate`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function saveQuestionDraft(
  accessToken: string,
  body: SaveQuestionDraftRequest,
): Promise<QuestionDetailResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/ai-question-studio/drafts`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Admin: Question Bank / Question Analytics (Phase 6) ---

export async function retireQuestion(accessToken: string, questionId: string): Promise<QuestionDetailResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/questions/${questionId}/retire`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function unretireQuestion(accessToken: string, questionId: string): Promise<QuestionDetailResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/questions/${questionId}/unretire`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function getQuestionUsage(accessToken: string, questionId: string): Promise<QuestionUsageResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/questions/${questionId}/usage`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function listQuestionAnalytics(
  accessToken: string,
  params?: { subject?: string; chapter?: string; difficulty?: string; page?: number; page_size?: number },
): Promise<Page<QuestionAnalyticsItem>> {
  const url = new URL(`${API_BASE_URL}/admin/question-analytics`);
  if (params?.subject) url.searchParams.set("subject", params.subject);
  if (params?.chapter) url.searchParams.set("chapter", params.chapter);
  if (params?.difficulty) url.searchParams.set("difficulty", params.difficulty);
  if (params?.page) url.searchParams.set("page", String(params.page));
  if (params?.page_size) url.searchParams.set("page_size", String(params.page_size));
  const res = await fetch(url, { headers: { Authorization: `Bearer ${accessToken}` }, cache: "no-store" });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function getChapterCoverage(accessToken: string): Promise<ChapterCoverageItem[]> {
  const res = await fetch(`${API_BASE_URL}/admin/question-analytics/coverage`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Admin: Test Templates / Test Library / Live Tests / Test Analytics (Phase 7) ---

export async function listTestTemplates(
  accessToken: string,
  params?: { status?: string; test_type?: string; standard?: string; page?: number; page_size?: number },
): Promise<Page<TestTemplateResponse>> {
  const url = new URL(`${API_BASE_URL}/admin/test-templates`);
  if (params?.status) url.searchParams.set("status", params.status);
  if (params?.test_type) url.searchParams.set("test_type", params.test_type);
  if (params?.standard) url.searchParams.set("standard", params.standard);
  if (params?.page) url.searchParams.set("page", String(params.page));
  if (params?.page_size) url.searchParams.set("page_size", String(params.page_size));
  const res = await fetch(url, { headers: { Authorization: `Bearer ${accessToken}` }, cache: "no-store" });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function createTestTemplate(accessToken: string, body: TestTemplateCreate): Promise<TestTemplateResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/test-templates`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function getTestTemplate(accessToken: string, templateId: string): Promise<TestTemplateResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/test-templates/${templateId}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function updateTestTemplate(
  accessToken: string,
  templateId: string,
  body: TestTemplateUpdate,
): Promise<TestTemplateResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/test-templates/${templateId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function setTestTemplateQuestions(
  accessToken: string,
  templateId: string,
  questionIds: string[],
): Promise<TestTemplateResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/test-templates/${templateId}/questions`, {
    method: "PUT",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify({ question_ids: questionIds }),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function publishTestTemplate(accessToken: string, templateId: string): Promise<TestTemplateResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/test-templates/${templateId}/publish`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function archiveTestTemplate(accessToken: string, templateId: string): Promise<TestTemplateResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/test-templates/${templateId}/archive`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function duplicateTestTemplate(accessToken: string, templateId: string): Promise<TestTemplateResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/test-templates/${templateId}/duplicate`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function assignTestTemplate(
  accessToken: string,
  templateId: string,
  body: AssignTemplateRequest,
): Promise<AssignTemplateResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/test-templates/${templateId}/assign`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function listTemplateAssignments(
  accessToken: string,
  templateId: string,
): Promise<TemplateAssignmentItem[]> {
  const res = await fetch(`${API_BASE_URL}/admin/test-templates/${templateId}/assignments`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function extendTemplateWindow(
  accessToken: string,
  templateId: string,
  availableUntil: string,
): Promise<TestTemplateResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/test-templates/${templateId}/extend-window`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify({ available_until: availableUntil }),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function listLiveTests(accessToken: string): Promise<LiveAttemptItem[]> {
  const res = await fetch(`${API_BASE_URL}/admin/live-tests`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function forceSubmitAttempt(accessToken: string, attemptId: string): Promise<{ status: string; score: number | null }> {
  const res = await fetch(`${API_BASE_URL}/admin/live-tests/${attemptId}/force-submit`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function getTemplateAnalytics(accessToken: string, templateId: string): Promise<TemplateAnalyticsItem> {
  const res = await fetch(`${API_BASE_URL}/admin/test-templates/${templateId}/analytics`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Admin: Dashboard / Platform Analytics (Phase 8) ---

export async function getDashboardSummary(accessToken: string): Promise<DashboardSummary> {
  const res = await fetch(`${API_BASE_URL}/admin/dashboard/summary`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function getPlatformAnalytics(accessToken: string): Promise<PlatformAnalytics> {
  const res = await fetch(`${API_BASE_URL}/admin/overview/summary`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Admin: AI Analysis (Phase 10) — every generate call is a real,
// billed Gemini request, never automatic. ---

export async function listAiAnalyses(
  accessToken: string,
  params?: { student_id?: string; status?: string; page?: number; page_size?: number },
): Promise<Page<StudentAiAnalysisListItem>> {
  const url = new URL(`${API_BASE_URL}/admin/ai-analysis`);
  if (params?.student_id) url.searchParams.set("student_id", params.student_id);
  if (params?.status) url.searchParams.set("status", params.status);
  if (params?.page) url.searchParams.set("page", String(params.page));
  if (params?.page_size) url.searchParams.set("page_size", String(params.page_size));
  const res = await fetch(url, { headers: { Authorization: `Bearer ${accessToken}` }, cache: "no-store" });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function getAiAnalysis(accessToken: string, analysisId: string): Promise<StudentAiAnalysisDetail> {
  const res = await fetch(`${API_BASE_URL}/admin/ai-analysis/${analysisId}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function generateAiAnalysis(
  accessToken: string,
  body: GenerateAnalysisRequest,
): Promise<StudentAiAnalysisDetail> {
  const res = await fetch(`${API_BASE_URL}/admin/ai-analysis/generate`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Admin: Adaptive Engine (Phase 10) ---

export async function getAdaptiveEngineConfig(accessToken: string): Promise<AdaptiveEngineConfigResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/adaptive-engine/config`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function listAdaptiveEngineVersions(accessToken: string): Promise<AdaptiveEngineConfigResponse[]> {
  const res = await fetch(`${API_BASE_URL}/admin/adaptive-engine/versions`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function saveAdaptiveEngineConfig(
  accessToken: string,
  body: AdaptiveEngineConfigCreate,
): Promise<AdaptiveEngineConfigResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/adaptive-engine/config`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function simulateAdaptiveEngine(accessToken: string, body: SimulateRequest): Promise<SimulateResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/adaptive-engine/simulate`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Admin: Recommendations (Phase 10) — real Recovery Engine output,
// annotated with admin pins; never a substitute for the real algorithm. ---

export async function getStudentRecommendations(
  accessToken: string,
  studentId: string,
): Promise<StudentRecommendationsResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/recommendations/students/${studentId}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function createRecommendationPin(
  accessToken: string,
  studentId: string,
  body: PinRecommendationRequest,
): Promise<RecommendationPinResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/recommendations/students/${studentId}/pins`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function unpinRecommendation(accessToken: string, pinId: string): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/admin/recommendations/pins/${pinId}`, {
    method: "DELETE",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!res.ok) return parseError(res);
}

// --- Admin: Notifications (Phase 11) — real email sends via the existing
// Resend integration; never a new provider. ---

export async function listNotificationTemplates(accessToken: string): Promise<NotificationTemplateResponse[]> {
  const res = await fetch(`${API_BASE_URL}/admin/notifications/templates`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function createNotificationTemplate(
  accessToken: string,
  body: NotificationTemplateCreate,
): Promise<NotificationTemplateResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/notifications/templates`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function updateNotificationTemplate(
  accessToken: string,
  templateId: string,
  body: NotificationTemplateUpdate,
): Promise<NotificationTemplateResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/notifications/templates/${templateId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function listNotifications(
  accessToken: string,
  params?: { page?: number; page_size?: number },
): Promise<Page<NotificationListItem>> {
  const url = new URL(`${API_BASE_URL}/admin/notifications`);
  if (params?.page) url.searchParams.set("page", String(params.page));
  if (params?.page_size) url.searchParams.set("page_size", String(params.page_size));
  const res = await fetch(url, { headers: { Authorization: `Bearer ${accessToken}` }, cache: "no-store" });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function getNotification(accessToken: string, notificationId: string): Promise<NotificationDetail> {
  const res = await fetch(`${API_BASE_URL}/admin/notifications/${notificationId}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function sendNotification(accessToken: string, body: SendNotificationRequest): Promise<NotificationDetail> {
  const res = await fetch(`${API_BASE_URL}/admin/notifications/send`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function listMyNotifications(accessToken: string): Promise<StudentNotificationItem[]> {
  const res = await fetch(`${API_BASE_URL}/notifications/mine`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function markNotificationRead(accessToken: string, deliveryId: string): Promise<StudentNotificationItem> {
  const res = await fetch(`${API_BASE_URL}/notifications/${deliveryId}/read`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Admin: Announcements (Phase 11) ---

export async function listAnnouncements(
  accessToken: string,
  params?: { page?: number; page_size?: number },
): Promise<Page<AnnouncementResponse>> {
  const url = new URL(`${API_BASE_URL}/admin/announcements`);
  if (params?.page) url.searchParams.set("page", String(params.page));
  if (params?.page_size) url.searchParams.set("page_size", String(params.page_size));
  const res = await fetch(url, { headers: { Authorization: `Bearer ${accessToken}` }, cache: "no-store" });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function createAnnouncement(accessToken: string, body: AnnouncementCreate): Promise<AnnouncementResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/announcements`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function updateAnnouncement(
  accessToken: string,
  announcementId: string,
  body: AnnouncementUpdate,
): Promise<AnnouncementResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/announcements/${announcementId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function archiveAnnouncement(accessToken: string, announcementId: string): Promise<AnnouncementResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/announcements/${announcementId}/archive`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function getMyActiveAnnouncements(accessToken: string): Promise<StudentAnnouncementItem[]> {
  const res = await fetch(`${API_BASE_URL}/announcements/active`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Admin + Student: Support Tickets (Phase 11) ---

export async function adminListTickets(
  accessToken: string,
  params?: { status?: string; priority?: string; page?: number; page_size?: number },
): Promise<Page<TicketListItem>> {
  const url = new URL(`${API_BASE_URL}/admin/support-tickets`);
  if (params?.status) url.searchParams.set("status", params.status);
  if (params?.priority) url.searchParams.set("priority", params.priority);
  if (params?.page) url.searchParams.set("page", String(params.page));
  if (params?.page_size) url.searchParams.set("page_size", String(params.page_size));
  const res = await fetch(url, { headers: { Authorization: `Bearer ${accessToken}` }, cache: "no-store" });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function adminGetTicket(accessToken: string, ticketId: string): Promise<TicketDetail> {
  const res = await fetch(`${API_BASE_URL}/admin/support-tickets/${ticketId}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function adminReplyToTicket(accessToken: string, ticketId: string, body: ReplyRequest): Promise<TicketDetail> {
  const res = await fetch(`${API_BASE_URL}/admin/support-tickets/${ticketId}/reply`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function adminUpdateTicket(
  accessToken: string,
  ticketId: string,
  body: UpdateTicketRequest,
): Promise<TicketDetail> {
  const res = await fetch(`${API_BASE_URL}/admin/support-tickets/${ticketId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function listMyTickets(accessToken: string): Promise<TicketListItem[]> {
  const res = await fetch(`${API_BASE_URL}/support-tickets/mine`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function getMyTicket(accessToken: string, ticketId: string): Promise<TicketDetail> {
  const res = await fetch(`${API_BASE_URL}/support-tickets/${ticketId}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function createMyTicket(accessToken: string, body: CreateTicketRequest): Promise<TicketDetail> {
  const res = await fetch(`${API_BASE_URL}/support-tickets`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function replyToMyTicket(accessToken: string, ticketId: string, body: ReplyRequest): Promise<TicketDetail> {
  const res = await fetch(`${API_BASE_URL}/support-tickets/${ticketId}/reply`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Admin: Admin Users (Phase 12) ---

export async function listAdminUsers(accessToken: string): Promise<AdminUserListItem[]> {
  const res = await fetch(`${API_BASE_URL}/admin/admin-users`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function inviteAdmin(accessToken: string, body: InviteAdminRequest): Promise<AdminInviteResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/admin-users/invite`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function updateAdminUser(accessToken: string, adminId: string, body: AdminUserUpdate): Promise<AdminUserListItem> {
  const res = await fetch(`${API_BASE_URL}/admin/admin-users/${adminId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function resetAdminPassword(accessToken: string, adminId: string): Promise<AdminResetPasswordResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/admin-users/${adminId}/reset-password`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Admin + any authenticated user: Roles & Permissions (Phase 12) ---

export async function getPermissionMatrix(accessToken: string): Promise<PermissionMatrixResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/roles-permissions/matrix`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function setPermissionGrant(accessToken: string, body: SetGrantRequest): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/admin/roles-permissions/grant`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
}

export async function getMyPermissions(accessToken: string): Promise<MyPermissionsResponse> {
  const res = await fetch(`${API_BASE_URL}/roles-permissions/my-permissions`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Admin: Audit Logs (Phase 12) — the real read UI over the Phase 2 ledger. ---

export async function listAuditLogs(
  accessToken: string,
  params?: { actor_id?: string; action?: string; entity_type?: string; date_from?: string; date_to?: string; page?: number; page_size?: number },
): Promise<Page<AuditLogItem>> {
  const url = new URL(`${API_BASE_URL}/admin/audit-logs`);
  if (params?.actor_id) url.searchParams.set("actor_id", params.actor_id);
  if (params?.action) url.searchParams.set("action", params.action);
  if (params?.entity_type) url.searchParams.set("entity_type", params.entity_type);
  if (params?.date_from) url.searchParams.set("date_from", params.date_from);
  if (params?.date_to) url.searchParams.set("date_to", params.date_to);
  if (params?.page) url.searchParams.set("page", String(params.page));
  if (params?.page_size) url.searchParams.set("page_size", String(params.page_size));
  const res = await fetch(url, { headers: { Authorization: `Bearer ${accessToken}` }, cache: "no-store" });
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Admin: System Health (Phase 12) — every check is real, never a fake green tick. ---

export async function getSystemHealth(accessToken: string): Promise<SystemHealthResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/system-health`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

// --- Admin + public: Platform Settings (Phase 12) — secrets are never
// returned as values, only a configured/not-configured status. ---

export async function getPlatformSettings(accessToken: string): Promise<PlatformSettingsResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/settings`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function updatePlatformSettings(accessToken: string, body: PlatformSettingsUpdate): Promise<PlatformSettingsResponse> {
  const res = await fetch(`${API_BASE_URL}/admin/settings`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) return parseError(res);
  return res.json();
}

export async function getPublicSettings(accessToken: string): Promise<PublicSettingsResponse> {
  const res = await fetch(`${API_BASE_URL}/settings/public`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!res.ok) return parseError(res);
  return res.json();
}
