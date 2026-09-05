import Link from "next/link";
import { notFound } from "next/navigation";
import { requireAdmin } from "@/lib/require-admin";
import { ApiError, getStudent, listBatches } from "@/lib/api";
import { Card, CardHeader, CardTitle } from "@/components/Card";
import Badge from "@/components/Badge";
import StatCard from "@/components/StatCard";
import { ArrowLeftIcon } from "@/components/Icons";
import StudentDetailActions from "./student-detail-actions";

const PLAN_TONE = { none: "neutral", pending: "signal", active: "helix", expired: "signal" } as const;

export default async function StudentDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const { accessToken } = await requireAdmin();

  let student;
  try {
    student = await getStudent(accessToken, id);
  } catch (err) {
    if (err instanceof ApiError) notFound();
    throw err;
  }
  const batches = await listBatches(accessToken, { is_active: true, page_size: 100 });

  return (
    <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-12">
      <Link href="/admin/students" className="inline-flex items-center gap-1.5 text-xs text-ink-60 hover:text-ink mb-4">
        <ArrowLeftIcon size={12} /> Back to Students
      </Link>

      <div className="flex items-center justify-between mb-8">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="font-serif text-xl text-ink">{student.full_name}</h1>
            <Badge tone={student.is_active ? "helix" : "neutral"}>{student.is_active ? "Active" : "Deactivated"}</Badge>
          </div>
          <p className="mt-1 text-sm text-ink-60">
            {student.email} {student.standard ? `· ${student.standard}` : ""}
          </p>
        </div>
        <StudentDetailActions accessToken={accessToken} student={student} batches={batches.items} />
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-5 mb-8">
        <StatCard label="Total Attempts" value={student.total_attempts} tone="rank" />
        <StatCard label="Submitted" value={student.submitted_attempts} tone="helix" />
        <StatCard
          label="Average Score"
          value={student.average_score !== null ? Math.round(student.average_score) : "—"}
          tone="helix"
        />
        <StatCard label="Plan" value={student.plan_status} tone="rank" />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-8">
        <Card>
          <CardHeader>
            <CardTitle as="h3" className="text-base">
              Enrollment
            </CardTitle>
          </CardHeader>
          <dl className="space-y-2 text-sm">
            <div className="flex justify-between">
              <dt className="text-ink-60">Batch</dt>
              <dd className="text-ink">{student.batch_name ?? "Unassigned"}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-ink-60">Plan</dt>
              <dd>
                <Badge tone={PLAN_TONE[student.plan_status]}>{student.plan_name ?? student.plan_status}</Badge>
              </dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-ink-60">Plan expires</dt>
              <dd className="text-ink">
                {student.plan_expires_at ? new Date(student.plan_expires_at).toLocaleDateString("en-US") : "—"}
              </dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-ink-60">Consent status</dt>
              <dd className="text-ink">{student.consent_status ?? "—"}</dd>
            </div>
          </dl>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle as="h3" className="text-base">
              Account
            </CardTitle>
          </CardHeader>
          <dl className="space-y-2 text-sm">
            <div className="flex justify-between">
              <dt className="text-ink-60">Phone</dt>
              <dd className="text-ink">
                {student.phone ?? "—"} {student.phone && (student.phone_verified ? "(verified)" : "(unverified)")}
              </dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-ink-60">Date of birth</dt>
              <dd className="text-ink">{student.date_of_birth ?? "—"}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-ink-60">Minor</dt>
              <dd className="text-ink">{student.is_minor ? "Yes" : "No"}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-ink-60">Joined</dt>
              <dd className="text-ink">{new Date(student.created_at).toLocaleDateString("en-US")}</dd>
            </div>
          </dl>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle as="h3" className="text-base">
            Recent Tests
          </CardTitle>
        </CardHeader>
        {student.recent_attempts.length === 0 ? (
          <p className="text-sm text-ink-60">No attempts yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-ink-60/15 text-ink-60 font-mono text-xs">
                  <th className="py-2 font-normal">Type</th>
                  <th className="py-2 font-normal">Status</th>
                  <th className="py-2 font-normal">Score</th>
                  <th className="py-2 font-normal">Date</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-ink-60/10">
                {student.recent_attempts.map((a) => (
                  <tr key={a.id}>
                    <td className="py-3 text-ink font-medium">{a.test_type}</td>
                    <td className="py-3 text-ink-60">{a.status}</td>
                    <td className="py-3 font-mono text-ink">{a.score !== null ? Math.round(a.score) : "—"}</td>
                    <td className="py-3 text-ink-60">
                      {a.submitted_at ? new Date(a.submitted_at).toLocaleDateString("en-US") : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </main>
  );
}
