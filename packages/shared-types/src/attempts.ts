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

// Raw score only — the topic/time/difficulty breakdown is Phase 5's
// Performance Analysis, not this one.
export interface AttemptResultResponse {
  attempt_id: string;
  score: number;
  max_possible_score: number;
  total_questions: number;
  correct_count: number;
  wrong_count: number;
  unattempted_count: number;
}
