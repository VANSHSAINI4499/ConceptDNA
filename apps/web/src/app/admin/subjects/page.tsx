import AdminStubPage from "@/components/admin/AdminStubPage";
import { LayersIcon } from "@/components/Icons";

export default function SubjectsPage() {
  return (
    <AdminStubPage
      title="Subjects"
      subtitle="Manage the top-level subject taxonomy questions are classified into."
      icon={<LayersIcon size={22} />}
      description="Subjects are currently a free-text field set by the classification pipeline, not an editable managed list."
    />
  );
}
