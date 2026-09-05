import { requireAdmin } from "@/lib/require-admin";
import { listLiveTests } from "@/lib/api";
import PageHeader from "@/components/admin/PageHeader";
import LiveTestsClient from "./live-tests-client";

export default async function LiveTestsPage() {
  const { accessToken } = await requireAdmin();
  const attempts = await listLiveTests(accessToken);

  return (
    <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-12">
      <PageHeader title="Live Tests" subtitle="Admin-assigned tests currently open and being attempted." />
      <div className="mt-8">
        <LiveTestsClient accessToken={accessToken} initialAttempts={attempts} />
      </div>
    </main>
  );
}
