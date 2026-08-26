import type {
  MilestoneProgressResponse,
  SubjectPerformanceItem,
  TestProgressionItem,
} from "@conceptdna/shared-types";

// Practice/Mock views work directly off TestProgressionItem (from
// /analytics/summary) — one row per submitted attempt, already cheap to
// fetch in bulk (a single query), which matters once a student has 20+
// practice attempts or 10+ mocks (see Progress-page.tsx's fetch comment).
export type PracticeAttempt = TestProgressionItem;
export type MockAttempt = TestProgressionItem;

// Diagnostic is intentionally richer and fetched per-attempt (see
// page.tsx) — diagnostics are low-cardinality by product design (a
// once-off baseline, occasionally repeated), so the extra per-attempt
// report fetch for subject-wise breakdown doesn't have the same
// scalability concern practice/mock would.
export interface DiagnosticAttemptView {
  attempt_id: string;
  test_id: string;
  submitted_at: string;
  score: number;
  max_possible_score: number;
  accuracy_percentage: number | null;
  time_taken_seconds: number;
  subject_breakdown: SubjectPerformanceItem[];
}

export interface ProgressData {
  practice: PracticeAttempt[];
  mock: MockAttempt[];
  diagnostic: DiagnosticAttemptView[];
  // How many Milestone attempts exist, real count from the same
  // /analytics/summary progression (phases_of_question.md Phase 6) — used
  // only so Progress doesn't show a false "not enough attempts" empty
  // state for a student who has only ever taken Milestone tests.
  // Detailed milestone tracking (status/score/date) stays owned by
  // Achievements (Phase 5), not duplicated here.
  milestoneAttemptCount: number;
  // Real, server-computed milestone status (Phase 4) — null if the fetch
  // failed or the milestone catalog is empty, never fabricated.
  milestones: MilestoneProgressResponse | null;
}
