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
