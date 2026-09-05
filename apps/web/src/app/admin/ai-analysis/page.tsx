import { requireAdmin } from "@/lib/require-admin";
import PageHeader from "@/components/admin/PageHeader";
import AiAnalysisClient from "./ai-analysis-client";

export default async function AiAnalysisPage() {
  const { accessToken } = await requireAdmin();

  return (
    <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-12">
      <PageHeader
        title="AI Analysis"
        subtitle="Real, admin-triggered Gemini performance analyses — each generation is a real, billed request."
      />
      <div className="mt-8">
        <AiAnalysisClient accessToken={accessToken} />
      </div>
    </main>
  );
}
