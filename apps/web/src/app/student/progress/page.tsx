import { requireStudent } from "@/lib/require-student";
import { getStudentAnalytics, getAttemptReport, getMilestoneProgress } from "@/shared/services";
import StudentHeader from "@/components/student/StudentHeader";
import PageContainer from "@/components/student/PageContainer";
import EmptyState from "@/components/EmptyState";
import { TrendingUpIcon } from "@/components/Icons";
import ProgressClient from "./progress-client";
import type { DiagnosticAttemptView, ProgressData } from "./types";
import type { MilestoneProgressResponse, StudentAnalyticsResponse } from "@conceptdna/shared-types";

export default async function ProgressPage() {
  const { accessToken } = await requireStudent();

  // Same source of truth as Test History and the Performance page's Score
  // Trend section — /analytics/summary's `progression`, built from the
  // student's real submitted Attempt/AttemptAnswer rows (see
  // app/analytics/service.py's compute_student_analytics). Practice and
  // Mock are read straight off this one aggregate query — cheap even at
  // 20+/10+ attempts. Each assessment type gets its own array; none are
  // ever combined into a single mixed trend.
  let analytics: StudentAnalyticsResponse | null = null;
  try {
    analytics = await getStudentAnalytics(accessToken);
  } catch {
    analytics = null;
  }

  const progression = analytics?.progression ?? [];
  const practice = progression.filter((p) => p.test_type === "practice");
  const mock = progression.filter((p) => p.test_type === "mock");
  const diagnosticSummaries = progression.filter((p) => p.test_type === "diagnostic");
  const milestoneAttemptCount = progression.filter((p) => p.test_type === "milestone").length;

  // Real, server-computed milestone status (Phase 4) — Achievements owns
  // the detailed view; Progress only needs enough to avoid a false empty
  // state and to point at Achievements from the Overview.
  let milestones: MilestoneProgressResponse | null = null;
  try {
    milestones = await getMilestoneProgress(accessToken);
  } catch {
    milestones = null;
  }

  // Diagnostic gets its own per-attempt fetch for the subject-wise
  // breakdown a baseline view needs (Attempt.report.subject_breakdown,
  // already computed once at submit time by finalize_attempt — nothing
  // recomputed here). This is deliberately NOT done for Practice/Mock:
  // diagnostics are low-cardinality by product design (a once-off
  // baseline, occasionally repeated), so N extra requests here doesn't
  // have the same scalability concern N would for 20+ practice attempts.
  const diagnostic: DiagnosticAttemptView[] = [];
  for (const d of diagnosticSummaries) {
    try {
      const report = await getAttemptReport(accessToken, d.attempt_id);
      diagnostic.push({
        attempt_id: report.attempt_id,
        test_id: report.test_id,
        submitted_at: d.submitted_at,
        score: report.score,
        max_possible_score: report.max_possible_score,
        accuracy_percentage: report.accuracy_percentage,
        time_taken_seconds: report.time_taken_seconds,
        subject_breakdown: report.subject_breakdown,
      });
    } catch {
      // Report unavailable (e.g. submitted before Phase 8) — skip rather
      // than breaking the whole Diagnostic tab for one bad attempt.
    }
  }

  const data: ProgressData = { practice, mock, diagnostic, milestoneAttemptCount, milestones };
  // Must include milestone attempts too — a student who has only ever
  // taken Milestone tests still has real, scored attempts and must not
  // see the empty state (the bug this phase's audit found and fixed).
  const totalAttempts = practice.length + mock.length + diagnostic.length + milestoneAttemptCount;

  return (
    <PageContainer maxWidth="xl">
      <StudentHeader title="Progress" subtitle="Your preparation trend over time, by assessment type." />

      {totalAttempts === 0 ? (
        <EmptyState
          icon={<TrendingUpIcon size={24} />}
          title="Not enough attempts yet to chart a trend"
          description="Complete a diagnostic, practice, or mock test to start tracking your progress here."
          actionLabel="Take a Test"
          actionHref="/student/tests/new"
        />
      ) : (
        <ProgressClient data={data} />
      )}
    </PageContainer>
  );
}
