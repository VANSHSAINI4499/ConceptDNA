import AdminStubPage from "@/components/admin/AdminStubPage";
import { DollarSignIcon } from "@/components/Icons";

export default function PaymentsPage() {
  return (
    <AdminStubPage
      title="Payments"
      subtitle="Transaction history across all students."
      icon={<DollarSignIcon size={22} />}
      description="Payment records depend on a real payment gateway integration, not built yet."
    />
  );
}
