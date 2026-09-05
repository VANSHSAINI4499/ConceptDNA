import { requireAdmin } from "@/lib/require-admin";
import { listCoupons, listPlans } from "@/lib/api";
import PageHeader from "@/components/admin/PageHeader";
import CouponsClient from "./coupons-client";

export default async function CouponsPage() {
  const { accessToken } = await requireAdmin();
  const [coupons, plans] = await Promise.all([
    listCoupons(accessToken, { page_size: 100 }),
    listPlans(),
  ]);

  return (
    <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-12">
      <PageHeader title="Coupons" subtitle="Discount codes validated and priced server-side at checkout." />
      <div className="mt-8">
        <CouponsClient accessToken={accessToken} initialCoupons={coupons.items} plans={plans} />
      </div>
    </main>
  );
}
