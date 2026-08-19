import AdminStubPage from "@/components/admin/AdminStubPage";
import { TargetIcon } from "@/components/Icons";

export default function RecommendationsPage() {
  return (
    <AdminStubPage
      title="Recommendations"
      subtitle="Review and tune the logic behind each student's Next Best Step."
      icon={<TargetIcon size={22} />}
      description="The Recovery Engine that drives per-student recommendations is Phase 6 work (per Phases.md) — not built yet."
    />
  );
}
