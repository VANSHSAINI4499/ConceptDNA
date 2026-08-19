import AdminStubPage from "@/components/admin/AdminStubPage";
import { BrainIcon } from "@/components/Icons";

export default function AiAnalysisPage() {
  return (
    <AdminStubPage
      title="AI Analysis"
      subtitle="Cohort-wide mistake patterns and concept-gap trends surfaced by AI."
      icon={<BrainIcon size={22} />}
      description="Cohort-level AI analysis is Phase 5 work (Performance Intelligence, per Phases.md) — not built yet."
    />
  );
}
