import { requireAdmin } from "@/lib/require-admin";
import { listPlans } from "@/lib/api";
import PageHeader from "@/components/admin/PageHeader";
import SubscriptionsClient from "./subscriptions-client";

export default async function SubscriptionsPage() {
  const { accessToken } = await requireAdmin();
  const plans = await listPlans();

  return (
    <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-12">
      <PageHeader
        title="Subscriptions"
        subtitle="Manual overrides only — the real purchase flow is Payments' checkout + webhook."
      />
      <div className="mt-8">
        <SubscriptionsClient accessToken={accessToken} plans={plans} />
      </div>
    </main>
  );
}
