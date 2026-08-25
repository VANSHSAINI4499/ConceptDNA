import type { TestResponse, StudentAnalyticsResponse, AirPredictionResponse } from "@conceptdna/shared-types";
import { requireStudent } from "@/lib/require-student";
import { listTests, getStudentAnalytics, getAirPrediction } from "@/shared/services";
import { StudentProvider } from "@/features/student/context/StudentContext";
import { DashboardView } from "@/features/student/dashboard/components/DashboardView";

export default async function StudentDashboardPage() {
  const { profile, accessToken } = await requireStudent();

  // Independent reads — run in parallel rather than sequentially, which
  // was compounding into several real seconds of dashboard load time by
  // the time this grew to four calls. Learning DNA is deliberately not
  // fetched here (Phase 6 per Phase-Prompts.md removed its dashboard
  // panel) — the endpoint and /student/learning-analysis page are
  // untouched, just no longer linked from the dashboard/sidebar.
  const [testsResult, analyticsResult, airPredictionResult] = await Promise.allSettled([
    listTests(accessToken),
    getStudentAnalytics(accessToken),
    getAirPrediction(accessToken),
  ]);

  const tests: TestResponse[] = testsResult.status === "fulfilled" ? testsResult.value : [];
  const analytics: StudentAnalyticsResponse | null =
    analyticsResult.status === "fulfilled" ? analyticsResult.value : null;
  const airPrediction: AirPredictionResponse | null =
    airPredictionResult.status === "fulfilled" ? airPredictionResult.value : null;

  return (
    <StudentProvider profile={profile} accessToken={accessToken}>
      <DashboardView profile={profile} tests={tests} analytics={analytics} airPrediction={airPrediction} />
    </StudentProvider>
  );
}
