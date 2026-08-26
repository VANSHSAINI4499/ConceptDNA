import { requireStudent } from "@/lib/require-student";
import { getStudentAnalytics } from "@/shared/services";
import StudentHeader from "@/components/student/StudentHeader";
import PageContainer from "@/components/student/PageContainer";
import EmptyState from "@/components/EmptyState";
import { TrendingUpIcon } from "@/components/Icons";
import ProgressClient from "./progress-client";
import type { StudentAnalyticsResponse } from "@conceptdna/shared-types";

export default async function ProgressPage() {
  const { accessToken } = await requireStudent();

  // Same source of truth as Test History and the Performance page's own
  // "Score Trend" section — /analytics/summary's `progression`, built from
  // the student's real submitted Attempt/AttemptAnswer rows (see
  // app/analytics/service.py's compute_student_analytics). Not a second,
  // competing query.
  let analytics: StudentAnalyticsResponse | null = null;
  try {
    analytics = await getStudentAnalytics(accessToken);
  } catch {
    analytics = null;
  }

  const progression = analytics?.progression ?? [];

  // A valid progress point needs a usable accuracy — the same
  // correct/attempted metric Test History shows, not raw score/max. A
  // diagnostic/mock with nothing actually answered has accuracy_percentage
  // = null (see compute_student_analytics) and is excluded here rather
  // than plotted as a fabricated 0%. Completed-but-unevaluated or
  // abandoned attempts never reach `progression` at all — that query
  // already filters to Attempt.status == "submitted".
  const eligible = progression.filter((p) => p.accuracy_percentage !== null);

  return (
    <PageContainer>
      <StudentHeader title="Progress" subtitle="Your preparation trend over time, test by test." />

      {eligible.length === 0 ? (
        <EmptyState
          icon={<TrendingUpIcon size={24} />}
          title="Not enough attempts yet to chart a trend"
          description="Progress tracking needs at least one completed, evaluated test to show a trend line. Your Performance page already has what's available today."
          actionLabel="View Performance"
          actionHref="/student/performance"
        />
      ) : (
        <ProgressClient items={eligible} />
      )}
    </PageContainer>
  );
}
