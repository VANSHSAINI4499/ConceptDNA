import { requireAdmin } from "@/lib/require-admin";
import { getTestTemplate } from "@/lib/api";
import PageHeader from "@/components/admin/PageHeader";
import CreateTestClient from "./create-test-client";

export default async function CreateTestPage({
  searchParams,
}: {
  searchParams: Promise<{ template_id?: string }>;
}) {
  const { accessToken } = await requireAdmin();
  const { template_id } = await searchParams;
  const existing = template_id ? await getTestTemplate(accessToken, template_id) : null;

  return (
    <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-12">
      <PageHeader
        title={existing ? `Edit: ${existing.name}` : "Create Test"}
        subtitle="Compose a test from the approved question bank."
      />
      <div className="mt-8">
        <CreateTestClient accessToken={accessToken} existingTemplate={existing} />
      </div>
    </main>
  );
}
