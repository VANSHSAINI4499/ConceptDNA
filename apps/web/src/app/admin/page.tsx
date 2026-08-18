import Link from "next/link";
import { requireAdmin } from "@/lib/require-admin";
import { listUploads } from "@/lib/api";
import Badge from "@/components/Badge";
import Button from "@/components/Button";
import { Card, CardHeader, CardTitle } from "@/components/Card";
import StatCard from "@/components/StatCard";
import MetricChart from "@/components/MetricChart";
import {
  UserIcon,
  TrendingUpIcon,
  FileTextIcon,
  CheckIcon,
  LayersIcon,
  SparklesIcon,
  AlertTriangleIcon,
  BrainIcon,
} from "@/components/Icons";

const STATUS_TONE = {
  uploaded: "neutral",
  processing: "signal",
  extracted: "helix",
  failed: "signal",
} as const;

// Illustrative — the admin analytics aggregation endpoint (active students, live tests,
// batch/topic rollups) doesn't exist yet (Phase 7-9 territory per Phases.md). Real data below:
// the uploads table. See Memory.md before wiring real numbers in here.
const KPIS = [
  { icon: UserIcon, label: "Active Students", value: "12,482", delta: "+8.4% vs last week", tone: "rank" as const },
  { icon: TrendingUpIcon, label: "New Enrollments", value: "284", delta: "+12.0% vs last week", tone: "helix" as const },
  { icon: FileTextIcon, label: "Tests Live", value: "6", delta: "3 ending today", tone: "signal" as const },
  { icon: CheckIcon, label: "Tests Completed Today", value: "1,284", delta: "+15.0% vs yesterday", tone: "helix" as const },
  { icon: LayersIcon, label: "Questions in Bank", value: "48,920", delta: "+320 this week", tone: "rank" as const },
  { icon: SparklesIcon, label: "AI Generated Questions", value: "32,480", delta: "+3,140 this week", tone: "rank" as const },
  { icon: AlertTriangleIcon, label: "Pending AI Review", value: "126", delta: "Needs your review", tone: "signal" as const },
  { icon: AlertTriangleIcon, label: "System Alerts", value: "4", delta: "Requires attention", tone: "signal" as const },
];

const LIVE_ACTIVITY = [
  { text: "Student CD-26-10284 started NEET Full Test #08", time: "2 min ago" },
  { text: "284 students are currently attempting Test #01", time: "5 min ago" },
  { text: "AI generated 1,134 personalized practice questions", time: "18 min ago" },
  { text: "42 students completed today's test", time: "30 min ago" },
  { text: "18 questions flagged by students", time: "1 hr ago" },
];

const TOP_BATCHES = [
  { name: "NEET 2026 - Batch A", students: 1842, avgScore: 612, avgAccuracy: "78%" },
  { name: "NEET 2026 - Dropper", students: 2306, avgScore: 598, avgAccuracy: "72%" },
  { name: "NEET 2027 - Batch A", students: 1298, avgScore: 585, avgAccuracy: "70%" },
];

const WEAK_TOPICS = [
  { topic: "Rotational Motion", subject: "Physics", accuracy: "42%" },
  { topic: "Thermodynamics", subject: "Physics", accuracy: "45%" },
  { topic: "Organic Chemistry", subject: "Chemistry", accuracy: "46%" },
  { topic: "Chemical Bonding", subject: "Chemistry", accuracy: "48%" },
  { topic: "Genetics", subject: "Botany", accuracy: "50%" },
];

const QUICK_ACTIONS = [
  { label: "Create New Test", href: "/admin/create-test" },
  { label: "View All Question Bank", href: "/admin/questions" },
  { label: "Add New Student", href: "/admin/students" },
  { label: "Upload Study Material", href: "/admin/upload" },
  { label: "Send Announcement", href: "/admin/system-health" },
  { label: "View Test Analytics", href: "/admin/analytics" },
];

export default async function AdminHomePage() {
  const { profile, accessToken } = await requireAdmin();
  const uploads = await listUploads(accessToken);

  return (
    <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-10">
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="font-serif text-xl text-ink">Welcome back, {profile.full_name || "Admin"}</h1>
          <p className="mt-1 text-sm text-ink-60">Here&apos;s what&apos;s happening with ConceptDNA today.</p>
        </div>
        <Link href="/admin/upload">
          <Button>Upload PDFs</Button>
        </Link>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-5 mb-8">
        {KPIS.map((k) => (
          <StatCard key={k.label} label={k.label} value={k.value} tone={k.tone} icon={<k.icon size={16} />} />
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
        <Card>
          <CardHeader>
            <CardTitle as="h3" className="text-base">Live Activity</CardTitle>
          </CardHeader>
          <ul className="space-y-3">
            {LIVE_ACTIVITY.map((a, i) => (
              <li key={i} className="flex items-start justify-between gap-3 text-sm border-b border-ink-60/10 last:border-0 pb-3 last:pb-0">
                <span className="text-ink">{a.text}</span>
                <span className="text-[11px] text-ink-60 shrink-0 font-mono">{a.time}</span>
              </li>
            ))}
          </ul>
        </Card>
        <MetricChart
          title="Performance Overview (All Students)"
          type="sparkline"
          data={[
            { label: "12 Aug", value: 540 },
            { label: "13 Aug", value: 556 },
            { label: "14 Aug", value: 570 },
            { label: "15 Aug", value: 561 },
            { label: "16 Aug", value: 588 },
            { label: "17 Aug", value: 605 },
            { label: "18 Aug", value: 612 },
          ]}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-8">
        <Card>
          <CardHeader>
            <CardTitle as="h3" className="text-base">Top Performing Batches</CardTitle>
          </CardHeader>
          <div className="space-y-3">
            {TOP_BATCHES.map((b) => (
              <div key={b.name} className="flex items-center justify-between text-xs">
                <span className="text-ink font-medium">{b.name}</span>
                <span className="text-ink-60">{b.students} · <span className="font-mono text-ink">{b.avgScore}</span> · {b.avgAccuracy}</span>
              </div>
            ))}
          </div>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle as="h3" className="text-base flex items-center gap-2">
              <BrainIcon size={14} className="text-signal" /> Weakest Topics
            </CardTitle>
          </CardHeader>
          <div className="space-y-3">
            {WEAK_TOPICS.map((t) => (
              <div key={t.topic} className="flex items-center justify-between text-xs">
                <span className="text-ink font-medium">{t.topic}</span>
                <span className="text-ink-60">{t.subject} · <span className="font-mono text-signal">{t.accuracy}</span></span>
              </div>
            ))}
          </div>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle as="h3" className="text-base">Quick Actions</CardTitle>
          </CardHeader>
          <div className="space-y-2">
            {QUICK_ACTIONS.map((a) => (
              <Link key={a.label} href={a.href} className="block text-xs text-helix font-medium hover:underline">
                {a.label} →
              </Link>
            ))}
          </div>
        </Card>
      </div>

      <Card padding="none" className="overflow-hidden">
        <div className="flex items-center justify-between px-6 pt-6 pb-4">
          <div>
            <h3 className="font-serif text-base font-semibold text-ink">Question-Paper Uploads</h3>
            <p className="text-xs text-ink-60 mt-0.5">Real extraction jobs from the ingestion pipeline.</p>
          </div>
          <div className="flex items-center gap-4 text-xs">
            <Link href="/admin/questions" className="text-helix font-medium">Review queue →</Link>
            <Link href="/admin/integrity-review" className="text-helix font-medium">Integrity review →</Link>
            <Link href="/admin/bulk-approve" className="text-helix font-medium">Bulk approve →</Link>
          </div>
        </div>
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-ink-60/15 text-ink-60 font-mono text-xs">
              <th className="py-2 px-6 font-normal">Filename</th>
              <th className="py-2 font-normal">Status</th>
              <th className="py-2 font-normal">Pages</th>
              <th className="py-2 px-6 font-normal">Uploaded</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-ink-60/10">
            {uploads.length === 0 && (
              <tr>
                <td colSpan={4} className="py-6 px-6 text-ink-60">
                  No uploads yet.
                </td>
              </tr>
            )}
            {uploads.map((u) => (
              <tr key={u.id}>
                <td className="py-3 px-6">
                  <Link href={`/admin/uploads/${u.id}`} className="text-helix font-medium hover:underline">
                    {u.filename}
                  </Link>
                </td>
                <td className="py-3">
                  <Badge tone={STATUS_TONE[u.status]}>{u.status}</Badge>
                </td>
                <td className="py-3 font-mono text-ink-60">{u.page_count ?? "—"}</td>
                <td className="py-3 px-6 text-ink-60">{new Date(u.created_at).toLocaleString("en-US")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </main>
  );
}
