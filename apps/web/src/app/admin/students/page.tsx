import Link from "next/link";
import { requireAdmin } from "@/lib/require-admin";
import { listBatches, listStudents } from "@/lib/api";
import PageHeader from "@/components/admin/PageHeader";
import AdminDataTable, { type AdminDataTableColumn } from "@/components/admin/AdminDataTable";
import Badge from "@/components/Badge";
import type { StudentListItem } from "@conceptdna/shared-types";
import { UsersIcon } from "@/components/Icons";
import StudentRowActions from "./student-row-actions";

const PLAN_TONE = { none: "neutral", pending: "signal", active: "helix", expired: "signal" } as const;

export default async function StudentsPage({
  searchParams,
}: {
  searchParams: Promise<{ search?: string; is_active?: string; batch_id?: string; plan_status?: string; page?: string }>;
}) {
  const { accessToken } = await requireAdmin();
  const sp = await searchParams;
  const page = Number(sp.page) || 1;

  const [students, batches] = await Promise.all([
    listStudents(accessToken, {
      search: sp.search || undefined,
      is_active: sp.is_active ? sp.is_active === "true" : undefined,
      batch_id: sp.batch_id || undefined,
      plan_status: sp.plan_status || undefined,
      page,
      page_size: 20,
    }),
    listBatches(accessToken, { is_active: true, page_size: 100 }),
  ]);

  const columns: AdminDataTableColumn<StudentListItem>[] = [
    {
      key: "name",
      header: "Name",
      render: (s) => (
        <Link href={`/admin/students/${s.id}`} className="font-medium text-ink hover:text-helix transition-colors">
          {s.full_name}
        </Link>
      ),
    },
    { key: "email", header: "Email", render: (s) => <span className="text-ink-60">{s.email}</span> },
    { key: "standard", header: "Standard", render: (s) => s.standard ?? "—" },
    { key: "batch", header: "Batch", render: (s) => s.batch_name ?? "—" },
    { key: "plan", header: "Plan", render: (s) => <Badge tone={PLAN_TONE[s.plan_status]}>{s.plan_status}</Badge> },
    {
      key: "status",
      header: "Account",
      render: (s) => <Badge tone={s.is_active ? "helix" : "neutral"}>{s.is_active ? "Active" : "Deactivated"}</Badge>,
    },
  ];

  function qs(overrides: Record<string, string | undefined>) {
    const params = new URLSearchParams();
    const merged = { search: sp.search, is_active: sp.is_active, batch_id: sp.batch_id, plan_status: sp.plan_status, ...overrides };
    for (const [k, v] of Object.entries(merged)) if (v) params.set(k, v);
    return `?${params.toString()}`;
  }

  return (
    <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-12">
      <PageHeader title="Students" subtitle="Directory of enrolled students." />

      <form method="GET" className="mt-6 flex flex-wrap gap-3">
        <input
          type="text"
          name="search"
          placeholder="Search name or email…"
          defaultValue={sp.search ?? ""}
          className="rounded border border-ink-60/30 bg-paper px-3 py-1.5 text-sm text-ink outline-none focus:border-helix min-w-[14rem]"
        />
        <select
          name="batch_id"
          defaultValue={sp.batch_id ?? ""}
          className="rounded border border-ink-60/30 bg-paper px-2 py-1.5 text-sm text-ink outline-none focus:border-helix"
        >
          <option value="">All batches</option>
          {batches.items.map((b) => (
            <option key={b.id} value={b.id}>
              {b.name}
            </option>
          ))}
        </select>
        <select
          name="plan_status"
          defaultValue={sp.plan_status ?? ""}
          className="rounded border border-ink-60/30 bg-paper px-2 py-1.5 text-sm text-ink outline-none focus:border-helix"
        >
          <option value="">All plan statuses</option>
          <option value="none">None</option>
          <option value="pending">Pending</option>
          <option value="active">Active</option>
          <option value="expired">Expired</option>
        </select>
        <select
          name="is_active"
          defaultValue={sp.is_active ?? ""}
          className="rounded border border-ink-60/30 bg-paper px-2 py-1.5 text-sm text-ink outline-none focus:border-helix"
        >
          <option value="">All accounts</option>
          <option value="true">Active</option>
          <option value="false">Deactivated</option>
        </select>
        <button type="submit" className="rounded-md bg-helix px-4 py-1.5 text-sm font-medium text-paper">
          Filter
        </button>
      </form>

      <div className="mt-6">
        <AdminDataTable
          columns={columns}
          rows={students.items}
          rowKey={(s) => s.id}
          emptyTitle="No students found"
          emptyDescription="Try a different search or filter."
          emptyIcon={<UsersIcon size={24} />}
          rowActions={(s) => <StudentRowActions accessToken={accessToken} student={s} />}
        />
        {students.total > students.page_size && (
          <div className="mt-4 flex justify-center gap-3 text-sm">
            {page > 1 && (
              <Link href={qs({ page: String(page - 1) })} className="text-helix hover:underline">
                ← Previous
              </Link>
            )}
            {page * students.page_size < students.total && (
              <Link href={qs({ page: String(page + 1) })} className="text-helix hover:underline">
                Next →
              </Link>
            )}
          </div>
        )}
      </div>
    </main>
  );
}
