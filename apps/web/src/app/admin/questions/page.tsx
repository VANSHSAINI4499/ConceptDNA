import Link from "next/link";
import { requireAdmin } from "@/lib/require-admin";
import FilterBar from "./filter-bar";

export default async function ReviewQueuePage() {
  const { accessToken } = await requireAdmin();

  return (
    <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-12">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-serif text-xl">Review queue</h1>
          <p className="mt-1 text-sm text-ink-60">
            Sorted lowest-confidence first — the questions that need a human look most.
          </p>
        </div>
        <Link href="/admin/uploads" className="text-sm text-helix underline">
          ← Uploads
        </Link>
      </div>

      <div className="mt-8">
        <FilterBar accessToken={accessToken} />
      </div>
    </main>
  );
}
