import { requireAdmin } from "@/lib/require-admin";
import { listSubjects } from "@/lib/api";
import PageHeader from "@/components/admin/PageHeader";
import SubjectsClient from "./subjects-client";

export default async function SubjectsPage() {
  const { accessToken } = await requireAdmin();
  const initial = await listSubjects(accessToken, { page_size: 100 });

  return (
    <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-12">
      <PageHeader
        title="Subjects"
        subtitle="Manage the top-level subject taxonomy, per standard (11th / 12th / dropper)."
      />
      <div className="mt-8">
        <SubjectsClient accessToken={accessToken} initialSubjects={initial.items} />
      </div>
    </main>
  );
}
