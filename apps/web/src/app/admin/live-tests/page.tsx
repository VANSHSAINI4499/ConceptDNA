import AdminStubPage from "@/components/admin/AdminStubPage";
import { ZapIcon } from "@/components/Icons";

export default function LiveTestsPage() {
  return (
    <AdminStubPage
      title="Live Tests"
      subtitle="Tests currently open and being attempted right now."
      icon={<ZapIcon size={22} />}
      description="Real-time in-progress-attempt tracking isn't wired to a live endpoint yet."
    />
  );
}
