import { requireAdmin } from "@/lib/require-admin";
import { getPlatformAnalytics } from "@/lib/api";
import PageHeader from "@/components/admin/PageHeader";
import StatCard from "@/components/StatCard";
import { Card, CardHeader, CardTitle } from "@/components/Card";
import MetricChart from "@/components/MetricChart";

export default async function PlatformAnalyticsPage() {
  const { accessToken } = await requireAdmin();
  const data = await getPlatformAnalytics(accessToken);

  return (
    <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-12">
      <PageHeader title="Analytics" subtitle="Cross-cohort trends — signups, activity, and outcomes at a glance." />

      <div className="grid grid-cols-2 md:grid-cols-4 gap-5 mt-8 mb-8">
        <StatCard label="Total Signups" value={data.funnel.signups} tone="rank" />
        <StatCard label="Enrolled" value={data.funnel.enrolled} tone="helix" />
        <StatCard label="Took First Test" value={data.funnel.took_first_test} tone="helix" />
        <StatCard label="Repeat Test Takers" value={data.funnel.repeat_test_taker} tone="rank" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
        <MetricChart
          title="Signups (last 30 days)"
          data={data.signups_by_day.map((d) => ({ label: d.date.slice(5), value: d.count }))}
        />
        <MetricChart
          title="Submitted Attempts (last 30 days)"
          data={data.submitted_attempts_by_day.map((d) => ({ label: d.date.slice(5), value: d.count }))}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader>
            <CardTitle as="h3" className="text-base">
              Platform Averages
            </CardTitle>
          </CardHeader>
          <div className="space-y-2 text-sm">
            <div className="flex items-center justify-between">
              <span className="text-ink-60">Total submitted attempts</span>
              <span className="font-mono text-ink">{data.total_attempts}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-ink-60">Average score</span>
              <span className="font-mono text-ink">{data.average_score !== null ? Math.round(data.average_score) : "—"}</span>
            </div>
          </div>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle as="h3" className="text-base">
              Subject-wise Performance
            </CardTitle>
          </CardHeader>
          {data.subject_performance.length === 0 ? (
            <p className="text-sm text-ink-60">No submitted attempts yet.</p>
          ) : (
            <ul className="space-y-2">
              {data.subject_performance.map((s) => (
                <li key={s.subject} className="flex items-center justify-between text-sm">
                  <span className="text-ink-60">{s.subject}</span>
                  <span className="font-mono text-ink">{Math.round(s.accuracy * 100)}%</span>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </main>
  );
}
