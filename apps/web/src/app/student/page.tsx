import type { TestResponse, StudentAnalyticsResponse } from "@conceptdna/shared-types";
import { requireStudent } from "@/lib/require-student";
import { listTests, getStudentAnalytics } from "@/shared/services";
import { StudentProvider } from "@/features/student/context/StudentContext";
import { DashboardView } from "@/features/student/dashboard/components/DashboardView";

export default async function StudentDashboardPage() {
  const { profile, accessToken } = await requireStudent();

  let tests: TestResponse[] = [];
  try {
    tests = await listTests(accessToken);
  } catch {
    tests = [];
  }

  let analytics: StudentAnalyticsResponse | null = null;
  try {
    analytics = await getStudentAnalytics(accessToken);
  } catch {
    analytics = null;
  }

  return (
    <StudentProvider profile={profile} accessToken={accessToken}>
      <DashboardView profile={profile} tests={tests} analytics={analytics} />
    </StudentProvider>
  );
}
