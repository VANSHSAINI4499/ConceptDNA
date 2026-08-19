import AdminStubPage from "@/components/admin/AdminStubPage";
import { TagIcon } from "@/components/Icons";

export default function CouponsPage() {
  return (
    <AdminStubPage
      title="Coupons"
      subtitle="Discount codes for enrollment and plan upgrades."
      icon={<TagIcon size={22} />}
      description="Coupon management depends on a real payment gateway integration, not built yet."
    />
  );
}
