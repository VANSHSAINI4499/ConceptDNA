import { requireAdmin } from "@/lib/require-admin";
import { listBatches, listStudents } from "@/lib/api";
import PageHeader from "@/components/admin/PageHeader";
import StatCard from "@/components/StatCard";
import EnrollmentsClient from "./enrollments-client";

// Bounded to 10 pages (1,000 students) so the summary counts stay accurate
// without an unbounded fetch loop — same convention as api.ts's
// findQuestionNeighbors. Comfortably covers this platform's real scale.
const SUMMARY_SCAN_MAX_PAGES = 10;
const SUMMARY_SCAN_PAGE_SIZE = 100;

export default async function EnrollmentsPage() {
  const { accessToken } = await requireAdmin();

  const students: Awaited<ReturnType<typeof listStudents>>["items"] = [];
  let total = Infinity;
  for (let page = 1; students.length < total && page <= SUMMARY_SCAN_MAX_PAGES; page++) {
    const result = await listStudents(accessToken, { page, page_size: SUMMARY_SCAN_PAGE_SIZE });
    total = result.total;
    students.push(...result.items);
  }
  const batches = await listBatches(accessToken, { is_active: true, page_size: 100 });

  const counts = { none: 0, pending: 0, active: 0, expired: 0 };
  for (const s of students) counts[s.plan_status] += 1;

  return (
    <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-12">
      <PageHeader title="Enrollments" subtitle="Plan status and batch assignment across the student base." />

      <div className="grid grid-cols-2 md:grid-cols-4 gap-5 mt-8 mb-8">
        <StatCard label="Active" value={counts.active} tone="helix" />
        <StatCard label="Pending" value={counts.pending} tone="signal" />
        <StatCard label="Expired" value={counts.expired} tone="signal" />
        <StatCard label="No plan" value={counts.none} tone="neutral" />
      </div>

      <EnrollmentsClient accessToken={accessToken} initialStudents={students} batches={batches.items} />
    </main>
  );
}
