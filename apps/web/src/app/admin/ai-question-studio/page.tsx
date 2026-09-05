import { requireAdmin } from "@/lib/require-admin";
import PageHeader from "@/components/admin/PageHeader";
import AiQuestionStudioClient from "./studio-client";

export default async function AiQuestionStudioPage() {
  const { accessToken } = await requireAdmin();

  return (
    <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-12">
      <PageHeader
        title="AI Question Studio"
        subtitle="Generate a new question with AI, edit it, then save it into the review pipeline."
      />
      <div className="mt-8">
        <AiQuestionStudioClient accessToken={accessToken} />
      </div>
    </main>
  );
}
