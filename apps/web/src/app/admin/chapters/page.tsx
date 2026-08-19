import AdminStubPage from "@/components/admin/AdminStubPage";
import { LayersIcon } from "@/components/Icons";

export default function ChaptersPage() {
  return (
    <AdminStubPage
      title="Chapters"
      subtitle="Manage the chapter/topic taxonomy under each subject."
      icon={<LayersIcon size={22} />}
      description="Chapters are currently a free-text field set by the classification pipeline, not an editable managed list."
    />
  );
}
