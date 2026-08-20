import type {
  TestResponse,
  StudentAnalyticsResponse,
  LearningDnaResponse,
  AirPredictionResponse,
} from "@conceptdna/shared-types";
import { requireStudent } from "@/lib/require-student";
import { listTests, getStudentAnalytics, getLearningDna, getAirPrediction } from "@/shared/services";
import { StudentProvider } from "@/features/student/context/StudentContext";
import { DashboardView } from "@/features/student/dashboard/components/DashboardView";

export default async function StudentDashboardPage() {
  const { profile, accessToken } = await requireStudent();

  // Independent reads — run in parallel rather than sequentially, which
  // was compounding into several real seconds of dashboard load time by
  // the time this grew to four calls.
  const [testsResult, analyticsResult, learningDnaResult, airPredictionResult] = await Promise.allSettled([
    listTests(accessToken),
    getStudentAnalytics(accessToken),
    getLearningDna(accessToken),
    getAirPrediction(accessToken),
  ]);

  const tests: TestResponse[] = testsResult.status === "fulfilled" ? testsResult.value : [];
  const analytics: StudentAnalyticsResponse | null =
    analyticsResult.status === "fulfilled" ? analyticsResult.value : null;
  const learningDna: LearningDnaResponse | null =
    learningDnaResult.status === "fulfilled" ? learningDnaResult.value : null;
  const airPrediction: AirPredictionResponse | null =
    airPredictionResult.status === "fulfilled" ? airPredictionResult.value : null;

  return (
    <StudentProvider profile={profile} accessToken={accessToken}>
      <DashboardView
        profile={profile}
        tests={tests}
        analytics={analytics}
        learningDna={learningDna}
        airPrediction={airPrediction}
      />
    </StudentProvider>
  );
}
