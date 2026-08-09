export type TestType = "diagnostic" | "practice" | "mock";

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
  difficulty_mix: Partial<Record<Difficulty, number>>;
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
}

// Deliberately no is_correct — a Student must never see the answer key while
// taking a test (see app/tests/schemas.py's StudentOptionResponse).
export interface StudentOptionResponse {
  id: string;
  option_type: "text" | "image" | "latex";
  content: string;
  order_index: number;
  label: string | null;
}

export interface StudentQuestionResponse {
  id: string;
  order_index: number;
  question_type: string;
  stem_text: string | null;
  options: StudentOptionResponse[];
  image_url: string;
}

export interface TestDetailResponse extends TestResponse {
  questions: StudentQuestionResponse[];
}
