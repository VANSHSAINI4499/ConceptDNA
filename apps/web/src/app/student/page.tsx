import type {
  TestResponse,
  StudentAnalyticsResponse,
  AirPredictionResponse,
  StudentAnnouncementItem,
} from "@conceptdna/shared-types";
import { requireStudent } from "@/lib/require-student";
import { listTests, getStudentAnalytics, getAirPrediction, getMyActiveAnnouncements, getPublicSettings } from "@/shared/services";
import { StudentProvider } from "@/features/student/context/StudentContext";
import { DashboardView } from "@/features/student/dashboard/components/DashboardView";
import { AnnouncementBanner } from "@/features/student/dashboard/components/AnnouncementBanner";

export default async function StudentDashboardPage() {
  const { profile, accessToken } = await requireStudent();

  // Independent reads — run in parallel rather than sequentially, which
  // was compounding into several real seconds of dashboard load time by
  // the time this grew to four calls. Learning DNA is deliberately not
  // fetched here (Phase 6 per Phase-Prompts.md removed its dashboard
  // panel) — the endpoint and /student/learning-analysis page are
  // untouched, just no longer linked from the dashboard/sidebar.
  const [testsResult, analyticsResult, airPredictionResult, announcementsResult, publicSettingsResult] =
    await Promise.allSettled([
      listTests(accessToken),
      getStudentAnalytics(accessToken),
      getAirPrediction(accessToken),
      getMyActiveAnnouncements(accessToken),
      getPublicSettings(accessToken),
    ]);

  const tests: TestResponse[] = testsResult.status === "fulfilled" ? testsResult.value : [];
  const analytics: StudentAnalyticsResponse | null =
    analyticsResult.status === "fulfilled" ? analyticsResult.value : null;
  const airPrediction: AirPredictionResponse | null =
    airPredictionResult.status === "fulfilled" ? airPredictionResult.value : null;
  const announcements: StudentAnnouncementItem[] =
    announcementsResult.status === "fulfilled" ? announcementsResult.value : [];
  const maintenanceMode = publicSettingsResult.status === "fulfilled" && publicSettingsResult.value.maintenance_mode;

  return (
    <StudentProvider profile={profile} accessToken={accessToken}>
      {(maintenanceMode || announcements.length > 0) && (
        <div className="mx-auto w-full max-w-5xl space-y-3 px-4 pt-6">
          {maintenanceMode && (
            <div className="rounded-lg border border-signal/30 bg-signal/5 px-4 py-3 text-sm text-ink">
              <span className="font-medium">Scheduled maintenance:</span> some features may be temporarily unavailable.
            </div>
          )}
          <AnnouncementBanner announcements={announcements} />
        </div>
      )}
      <DashboardView profile={profile} tests={tests} analytics={analytics} airPrediction={airPrediction} />
    </StudentProvider>
  );
}
