import AdminStubPage from "@/components/admin/AdminStubPage";
import { FileTextIcon } from "@/components/Icons";

export default function TestLibraryPage() {
  return (
    <AdminStubPage
      title="Test Library"
      subtitle="Browse every test that's been created, scheduled, or run."
      icon={<FileTextIcon size={22} />}
      description="A browsable library of created tests isn't wired to a real endpoint yet."
      actionLabel="Create a Test"
      actionHref="/admin/create-test"
    />
  );
}
