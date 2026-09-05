import Link from "next/link";
import { requireAdmin } from "@/lib/require-admin";
import { listTestTemplates, listBatches } from "@/lib/api";
import PageHeader from "@/components/admin/PageHeader";
import Button from "@/components/Button";
import TestLibraryClient from "./test-library-client";

export default async function TestLibraryPage() {
  const { accessToken } = await requireAdmin();
  const [templates, batches] = await Promise.all([
    listTestTemplates(accessToken, { page_size: 100 }),
    listBatches(accessToken, { is_active: true, page_size: 100 }),
  ]);

  return (
    <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-12">
      <PageHeader
        title="Test Library"
        subtitle="Every test that's been created, scheduled, or run."
        actions={
          <Link href="/admin/create-test">
            <Button>Create Test</Button>
          </Link>
        }
      />
      <div className="mt-8">
        <TestLibraryClient accessToken={accessToken} initialTemplates={templates.items} batches={batches.items} />
      </div>
    </main>
  );
}
