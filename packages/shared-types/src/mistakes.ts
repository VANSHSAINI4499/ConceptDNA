// Mirrors app/tests/schemas.py's MistakeItem/MistakeBookResponse exactly.
// A read view over already-persisted AttemptAnswer/Question/Option rows —
// there is no separate "mistakes" table.

export interface MistakeItem {
  question_id: string;
  test_id: string;
  attempt_id: string;
  subject: string;
  chapter: string | null;
  topic: string | null;
  difficulty: string | null;
  question_type: string;
  stem_text: string | null;
  image_url: string | null;
  selected_option_id: string | null;
  selected_option_content: string | null;
  selected_option_label: string | null;
  correct_option_id: string | null;
  correct_option_content: string | null;
  correct_option_label: string | null;
  explanation: string | null;
  // How many of the student's submitted attempts have this question marked
  // wrong — collapsed to one item per question rather than one row per
  // occurrence (see app/tests/service.py's list_student_mistakes).
  times_wrong: number;
  last_attempted_at: string | null;
}

export interface MistakeBookResponse {
  items: MistakeItem[];
  total: number;
}
