import AdminStubPage from "@/components/admin/AdminStubPage";
import { UsersIcon } from "@/components/Icons";

export default function EnrollmentsPage() {
  return (
    <AdminStubPage
      title="Enrollments"
      subtitle="New sign-ups and plan activations over time."
      icon={<UsersIcon size={22} />}
      description="Enrollment tracking depends on the billing integration, which isn't wired to a real payment gateway yet."
    />
  );
}
