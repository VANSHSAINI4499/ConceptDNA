import AdminStubPage from "@/components/admin/AdminStubPage";
import { BookOpenIcon } from "@/components/Icons";

export default function AdminStudyMaterialPage() {
  return (
    <AdminStubPage
      title="Study Material"
      subtitle="Upload and manage notes, formula sheets, and reference material."
      icon={<BookOpenIcon size={22} />}
      description="Study material management ships alongside the Recovery Engine (Phase 6) — not built yet."
    />
  );
}
