import { requireAdmin } from "@/lib/require-admin";
import PageHeader from "@/components/admin/PageHeader";
import PaymentsClient from "./payments-client";

export default async function PaymentsPage() {
  const { accessToken } = await requireAdmin();

  return (
    <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-12">
      <PageHeader title="Payments" subtitle="Transaction history across all students." />
      <div className="mt-8">
        <PaymentsClient accessToken={accessToken} />
      </div>
    </main>
  );
}
