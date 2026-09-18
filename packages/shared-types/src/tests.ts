export type TestType = "diagnostic" | "practice" | "mock" | "milestone";

export type TestStatus = "in_progress" | "submitted" | "abandoned";

export interface Test {
  id: string;
  test_type: TestType;
  student_id: string;
  status: TestStatus;
  config: Record<string, unknown> | null;
  created_at: string;
  started_at: string | null;
  submitted_at: string | null;
}

export interface TestQuestion {
  id: string;
  test_id: string;
  question_id: string;
  order_index: number;
}

// --- Phase 4: Test Engine (student-facing) response/request shapes ---
// Mirror app/tests/schemas.py exactly.

export type Difficulty = "easy" | "medium" | "hard";

export interface PracticeConfig {
  subject: string;
  chapter?: string | null;
  topic?: string | null;
  count: number;
  // Optional (Phase 8, phases_of_question.md): omit to let the server
  // personalize it from this student's real TopicMastery instead of a
  // client-chosen preset.
  difficulty_mix?: Partial<Record<Difficulty, number>>;
  // "Practice Similar" from a bookmark excludes the bookmarked question
  // itself — a narrow, explicit exclusion, not general seen-question
  // avoidance (that's a separate, later concern).
  exclude_question_ids?: string[] | null;
}

export interface TestCreateRequest {
  test_type: TestType;
  config?: PracticeConfig | null;
}

export interface TestResponse {
  id: string;
  test_type: TestType;
  status: TestStatus;
  config: Record<string, unknown>;
  question_count: number;
  latest_attempt_id: string | null;
  score?: number | null;
  created_at: string;
  started_at: string | null;
  submitted_at: string | null;
  // Phase 7: null only for a test generated before this field existed —
  // those keep their pre-existing untimed behavior.
  duration_seconds: number | null;
  // Phase 10: denormalized from the latest attempt's persisted report
  // (Phase 8) so Test History can list many tests without an N+1 report
  // fetch per row. Null for a test with no submitted attempt, or one
  // submitted before Phase 8.
  accuracy_percentage: number | null;
  time_taken_seconds: number | null;
}

// is_correct/explanation are only ever non-null once the parent Test's own
// status is "submitted" — never during an in-progress attempt (see
// app/tests/schemas.py's StudentOptionResponse / StudentQuestionResponse).
export interface StudentOptionResponse {
  id: string;
  option_type: "text" | "image" | "latex";
  content: string;
  // A real, admin-cropped asset. Null until an admin crops one, in which
  // case the frontend falls back to `content` (the AI-written description).
  image_url: string | null;
  order_index: number;
  label: string | null;
  is_correct: boolean | null;
}

export interface StudentQuestionResponse {
  id: string;
  order_index: number;
  question_type: string;
  stem_text: string | null;
  // Structured-question-content initiative, Phase 4 — see
  // components/content/StructuredQuestionContent.tsx for the shapes this
  // takes per question_type. Null whenever question_type is
  // single_correct or the structure couldn't be confidently parsed.
  structured_content: Record<string, unknown> | null;
  // stem_text up to (not including) the content structured_content
  // already covers — use this instead of stem_text when
  // structured_content is present, so the same content doesn't render
  // twice (once as prose, once in the table/blocks). Always null when
  // structured_content is null; fall back to the full stem_text then.
  intro_text: string | null;
  options: StudentOptionResponse[];
  image_url: string | null;
  explanation: string | null;
}

export interface TestDetailResponse extends TestResponse {
  questions: StudentQuestionResponse[];
}
