export type AttemptStatus = "in_progress" | "submitted" | "abandoned";

// Learning DNA only updates from submitted attempts — see Rules.md.
export interface Attempt {
  id: string;
  test_id: string;
  student_id: string;
  status: AttemptStatus;
  started_at: string;
  submitted_at: string | null;
  score: number | null;
}

export interface AttemptAnswer {
  id: string;
  attempt_id: string;
  question_id: string;
  selected_option_id: string | null;
  is_correct: boolean | null;
  time_spent_seconds: number | null;
  answered_at: string | null;
}

// --- Phase 4: Test Engine response/request shapes — mirror app/tests/schemas.py ---

export interface SubmitAnswerRequest {
  question_id: string;
  selected_option_id?: string | null;
  time_spent_seconds?: number | null;
}

export interface AttemptResponse {
  id: string;
  test_id: string;
  status: AttemptStatus;
  started_at: string;
  submitted_at: string | null;
  score: number | null;
  // Phase 7: both null when the parent test has no duration_seconds
  // (untimed, pre-Phase-7 test). remaining_seconds is computed fresh by
  // the backend on every response — always re-fetch it, never derive it
  // client-side from the browser's own clock (app/tests/service.py's
  // attempt_remaining_seconds is the only source of truth).
  expires_at: string | null;
  remaining_seconds: number | null;
}

export interface AttemptAnswerResponse {
  question_id: string;
  selected_option_id: string | null;
  is_correct: boolean | null;
  time_spent_seconds: number | null;
  answered_at: string | null;
}

export interface AttemptDetailResponse extends AttemptResponse {
  answers: AttemptAnswerResponse[];
}

// Raw score only, returned immediately on submit — the full breakdown is
// AttemptReportResponse below (Phase 8), fetched separately.
export interface AttemptResultResponse {
  attempt_id: string;
  score: number;
  max_possible_score: number;
  total_questions: number;
  correct_count: number;
  wrong_count: number;
  unattempted_count: number;
}

// --- Phase 8: individual test performance report — mirrors
// app/tests/schemas.py exactly. Persisted once at submit time
// (finalize_attempt), never recomputed/overwritten afterward.

export interface QuestionPerformanceItem {
  question_id: string;
  order_index: number;
  subject: string;
  difficulty: string;
  is_correct: boolean | null; // null means unattempted
  time_spent_seconds: number | null;
}

export interface SubjectPerformanceItem {
  subject: string;
  total: number;
  correct: number;
  wrong: number;
  unattempted: number;
  accuracy_percentage: number | null;
}

export interface DifficultyPerformanceItem {
  difficulty: string;
  total: number;
  correct: number;
  wrong: number;
  unattempted: number;
  accuracy_percentage: number | null;
}

export interface AttemptReportResponse {
  attempt_id: string;
  test_id: string;
  total_questions: number;
  correct_count: number;
  wrong_count: number;
  unattempted_count: number;
  score: number;
  max_possible_score: number;
  accuracy_percentage: number;
  time_taken_seconds: number;
  subject_breakdown: SubjectPerformanceItem[];
  difficulty_breakdown: DifficultyPerformanceItem[];
  question_breakdown: QuestionPerformanceItem[];
  generated_at: string;
}
