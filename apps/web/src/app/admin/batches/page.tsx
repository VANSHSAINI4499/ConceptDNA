import { requireAdmin } from "@/lib/require-admin";
import { listBatches } from "@/lib/api";
import PageHeader from "@/components/admin/PageHeader";
import BatchesClient from "./batches-client";

export default async function BatchesPage() {
  const { accessToken } = await requireAdmin();
  const batches = await listBatches(accessToken, { page_size: 100 });

  return (
    <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-12">
      <PageHeader title="Batches" subtitle="Group students into cohorts and track batch-level headcount." />
      <div className="mt-8">
        <BatchesClient accessToken={accessToken} initialBatches={batches.items} />
      </div>
    </main>
  );
}
