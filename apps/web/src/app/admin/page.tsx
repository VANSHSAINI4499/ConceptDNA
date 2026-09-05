import Link from "next/link";
import { requireAdmin } from "@/lib/require-admin";
import { listUploads, listQuestions, listFailedJobs, getDashboardSummary } from "@/lib/api";
import Badge from "@/components/Badge";
import Button from "@/components/Button";
import { Card, CardHeader, CardTitle } from "@/components/Card";
import StatCard from "@/components/StatCard";
import {
  UserIcon,
  TrendingUpIcon,
  FileTextIcon,
  LayersIcon,
  AlertTriangleIcon,
  BrainIcon,
} from "@/components/Icons";

const STATUS_TONE = {
  uploaded: "neutral",
  processing: "signal",
  extracted: "helix",
  failed: "signal",
} as const;

const QUICK_ACTIONS = [
  { label: "Create New Test", href: "/admin/create-test" },
  { label: "View All Question Bank", href: "/admin/questions" },
  { label: "Add New Student", href: "/admin/students" },
  { label: "Upload Study Material", href: "/admin/upload" },
  { label: "Upload Question Paper + Answer Key", href: "/admin/question-papers" },
  { label: "Send Announcement", href: "/admin/notifications" },
  { label: "View Test Analytics", href: "/admin/analytics" },
];

function timeAgo(dateStr: string): string {
  const diffMs = Date.now() - new Date(dateStr).getTime();
  const mins = Math.floor(diffMs / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins} min ago`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours} hr ago`;
  return `${Math.floor(hours / 24)}d ago`;
}

export default async function AdminHomePage() {
  const { profile, accessToken } = await requireAdmin();

  const uploads = await listUploads(accessToken);

  // page_size:1 — only .total is needed, not the rows themselves.
  const [approvedQuestions, pendingQuestions, failedJobs, summary] = await Promise.all([
    listQuestions(accessToken, { status: "approved", page_size: 1 }),
    listQuestions(accessToken, { status: "pending_review", page_size: 1 }),
    listFailedJobs(accessToken),
    getDashboardSummary(accessToken),
  ]);

  const processingUploads = uploads.filter((u) => u.status === "processing").length;
  const failedUploads = uploads.filter((u) => u.status === "failed").length;
  const recentUploads = [...uploads]
    .sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime())
    .slice(0, 6);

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

      <div className="grid grid-cols-2 md:grid-cols-3 gap-5 mb-8">
        <StatCard label="Total Uploads" value={uploads.length} tone="rank" icon={<FileTextIcon size={16} />} />
        <StatCard label="Questions in Bank" value={approvedQuestions.total} tone="helix" icon={<LayersIcon size={16} />} />
        <StatCard
          label="Pending AI Review"
          value={pendingQuestions.total}
          tone={pendingQuestions.total > 0 ? "signal" : "helix"}
          icon={<AlertTriangleIcon size={16} />}
        />
        <StatCard
          label="Failed Extraction Jobs"
          value={failedJobs.length}
          tone={failedJobs.length > 0 ? "signal" : "helix"}
          icon={<AlertTriangleIcon size={16} />}
        />
        <StatCard label="Active Students" value={summary.active_students} tone="rank" icon={<UserIcon size={16} />} />
        <StatCard label="New Enrollments (7d)" value={summary.new_enrollments_7d} tone="rank" icon={<TrendingUpIcon size={16} />} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
        <Card>
          <CardHeader>
            <CardTitle as="h3" className="text-base">Recent Upload Activity</CardTitle>
          </CardHeader>
          {recentUploads.length === 0 ? (
            <p className="text-xs text-ink-60">No uploads yet.</p>
          ) : (
            <ul className="space-y-3">
              {recentUploads.map((u) => (
                <li
                  key={u.id}
                  className="flex items-start justify-between gap-3 text-sm border-b border-ink-60/10 last:border-0 pb-3 last:pb-0"
                >
                  <span className="text-ink truncate">
                    {u.filename} <span className="text-ink-60">— {u.status}</span>
                  </span>
                  <span className="text-[11px] text-ink-60 shrink-0 font-mono">{timeAgo(u.created_at)}</span>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card>
          <CardHeader>
            <CardTitle as="h3" className="text-base">Ingestion Pipeline Status</CardTitle>
          </CardHeader>
          <div className="space-y-3">
            <div className="flex items-center justify-between text-sm">
              <span className="text-ink">Processing</span>
              <span className="font-mono text-ink">{processingUploads}</span>
            </div>
            <div className="flex items-center justify-between text-sm">
              <span className="text-ink">Failed</span>
              <span className="font-mono text-signal">{failedUploads}</span>
            </div>
            <div className="flex items-center justify-between text-sm">
              <span className="text-ink">Approved questions</span>
              <span className="font-mono text-helix">{approvedQuestions.total}</span>
            </div>
            <div className="flex items-center justify-between text-sm">
              <span className="text-ink">Pending review</span>
              <span className="font-mono text-ink">{pendingQuestions.total}</span>
            </div>
          </div>
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-8">
        <Card>
          <CardHeader>
            <CardTitle as="h3" className="text-base">Batches</CardTitle>
          </CardHeader>
          <div className="space-y-2 text-sm">
            <div className="flex items-center justify-between">
              <span className="text-ink-60">Active batches</span>
              <span className="font-mono text-ink">{summary.active_batches}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-ink-60">Total batches</span>
              <span className="font-mono text-ink-60">{summary.total_batches}</span>
            </div>
          </div>
          <Link href="/admin/batches" className="mt-3 block text-xs text-helix font-medium hover:underline">
            Manage batches →
          </Link>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle as="h3" className="text-base flex items-center gap-2">
              <BrainIcon size={14} className="text-signal" /> Weakest Topics (All Students)
            </CardTitle>
          </CardHeader>
          {summary.weakest_topics.length === 0 ? (
            <p className="text-xs text-ink-60 leading-relaxed">
              Not enough submitted attempts yet to compute a reliable cross-student rollup.
            </p>
          ) : (
            <ul className="space-y-2">
              {summary.weakest_topics.map((t) => (
                <li key={`${t.subject}-${t.topic}`} className="flex items-center justify-between text-xs">
                  <span className="text-ink-60 truncate">
                    {t.topic} <span className="text-ink-60/70">({t.subject})</span>
                  </span>
                  <span className="font-mono text-signal shrink-0">{Math.round(t.average_accuracy_mastery)}%</span>
                </li>
              ))}
            </ul>
          )}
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
