import { requireAdmin } from "@/lib/require-admin";
import PageHeader from "@/components/admin/PageHeader";
import SupportTicketsClient from "./support-tickets-client";

export default async function SupportTicketsPage() {
  const { accessToken } = await requireAdmin();

  return (
    <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-12">
      <PageHeader title="Support Tickets" subtitle="Student-reported issues and questions awaiting a reply." />
      <div className="mt-8">
        <SupportTicketsClient accessToken={accessToken} />
      </div>
    </main>
  );
}
