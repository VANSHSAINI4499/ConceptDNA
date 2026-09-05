import { requireAdmin } from "@/lib/require-admin";
import { listTestTemplates } from "@/lib/api";
import PageHeader from "@/components/admin/PageHeader";
import TestAnalyticsClient from "./test-analytics-client";

export default async function TestAnalyticsPage({
  searchParams,
}: {
  searchParams: Promise<{ template_id?: string }>;
}) {
  const { accessToken } = await requireAdmin();
  const { template_id } = await searchParams;
  const templates = await listTestTemplates(accessToken, { status: "published", page_size: 100 });

  return (
    <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-12">
      <PageHeader title="Test Analytics" subtitle="Per-test results — score distribution, toppers, and chapter-wise accuracy." />
      <div className="mt-8">
        <TestAnalyticsClient accessToken={accessToken} templates={templates.items} initialTemplateId={template_id ?? null} />
      </div>
    </main>
  );
}
