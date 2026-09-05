import { requireAdmin } from "@/lib/require-admin";
import PageHeader from "@/components/admin/PageHeader";
import AuditLogsClient from "./audit-logs-client";

export default async function AuditLogsPage() {
  const { accessToken } = await requireAdmin();

  return (
    <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-12">
      <PageHeader title="Audit Logs" subtitle="Every mutating admin action, most recent first." />
      <div className="mt-8">
        <AuditLogsClient accessToken={accessToken} />
      </div>
    </main>
  );
}
