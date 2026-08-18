import Link from "next/link";
import { requireAdmin } from "@/lib/require-admin";
import IntegrityReviewTable from "./integrity-review-table";

export default async function IntegrityReviewPage() {
  const { accessToken } = await requireAdmin();

  return (
    <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-12">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-serif text-xl">Answer-key integrity review</h1>
          <p className="mt-1 text-sm text-ink-60">
            Questions where the stored answer key disagrees with the AI-generated explanation
            (scripts/question_bank_integrity_audit.py). Each one needs a human decision — the
            audit only reports the disagreement, it never resolves it.
          </p>
        </div>
        <Link href="/admin/questions" className="text-sm text-helix underline">
          ← Review queue
        </Link>
      </div>

      <div className="mt-8">
        <IntegrityReviewTable accessToken={accessToken} />
      </div>
    </main>
  );
}
