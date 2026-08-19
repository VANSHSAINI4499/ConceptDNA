import AdminStubPage from "@/components/admin/AdminStubPage";
import { CreditCardIcon } from "@/components/Icons";

export default function SubscriptionsPage() {
  return (
    <AdminStubPage
      title="Subscriptions"
      subtitle="Active plans across the student base."
      icon={<CreditCardIcon size={22} />}
      description="Subscription management depends on a real payment gateway integration, not built yet."
    />
  );
}
