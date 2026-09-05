import { requireAdmin } from "@/lib/require-admin";
import PageHeader from "@/components/admin/PageHeader";
import RecommendationsClient from "./recommendations-client";

export default async function RecommendationsPage() {
  const { accessToken } = await requireAdmin();

  return (
    <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-12">
      <PageHeader
        title="Recommendations"
        subtitle="The real Recovery Engine output per student, with admin pins for follow-up."
      />
      <div className="mt-8">
        <RecommendationsClient accessToken={accessToken} />
      </div>
    </main>
  );
}
