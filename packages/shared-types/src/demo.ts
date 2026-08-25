// Mirrors app/demo/schemas.py exactly. The public /demo test's only
// backend touchpoint — everything else about the demo (questions, timer,
// scoring) is a static frontend bundle, by design.

export interface CreateDemoAttemptRequest {
  name: string;
}

export interface DemoSubjectBreakdownItem {
  subject: string;
  correct: number;
  total: number;
}

export interface SubmitDemoAttemptRequest {
  total_questions: number;
  correct_count: number;
  wrong_count: number;
  unattempted_count: number;
  score: number;
  accuracy_percentage: number;
  subject_breakdown: DemoSubjectBreakdownItem[];
}

export interface DemoAttemptResponse {
  id: string;
  name: string;
  status: "in_progress" | "submitted";
  created_at: string;
  submitted_at: string | null;
  total_questions: number | null;
  correct_count: number | null;
  wrong_count: number | null;
  unattempted_count: number | null;
  score: number | null;
  accuracy_percentage: number | null;
  subject_breakdown: DemoSubjectBreakdownItem[] | null;
}
