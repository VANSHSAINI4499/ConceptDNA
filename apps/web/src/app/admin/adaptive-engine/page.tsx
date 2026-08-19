import AdminStubPage from "@/components/admin/AdminStubPage";
import { ZapIcon } from "@/components/Icons";

export default function AdaptiveEnginePage() {
  return (
    <AdminStubPage
      title="Adaptive Engine"
      subtitle="Tune how question difficulty adapts to a student's live performance."
      icon={<ZapIcon size={22} />}
      description="Adaptive test generation isn't built yet — see Phases.md Phase 4 (Test Engine)."
    />
  );
}
