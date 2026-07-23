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
