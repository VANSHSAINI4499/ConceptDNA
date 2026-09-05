import { requireAdmin } from "@/lib/require-admin";
import PageHeader from "@/components/admin/PageHeader";
import QuestionBankClient from "./question-bank-client";

export default async function QuestionBankPage() {
  const { accessToken } = await requireAdmin();

  return (
    <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-12">
      <PageHeader
        title="Question Bank"
        subtitle="Browse and search the published question bank. Retired questions are hidden by default."
      />
      <div className="mt-8">
        <QuestionBankClient accessToken={accessToken} />
      </div>
    </main>
  );
}
