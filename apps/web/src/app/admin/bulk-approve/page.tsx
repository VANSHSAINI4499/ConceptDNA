import { listUploads } from "@/lib/api";
import { requireAdmin } from "@/lib/require-admin";
import BulkApproveForm from "./bulk-approve-form";

export default async function BulkApprovePage() {
  const { accessToken } = await requireAdmin();
  const uploads = await listUploads(accessToken);

  return (
    <main className="mx-auto w-full max-w-xl flex-1 px-4 py-12">
      <h1 className="font-serif text-xl">Bulk approve</h1>
      <p className="mt-1 text-sm text-ink-60">
        Approve every pending question at or above a confidence threshold in one step — a preview
        always comes first, and nothing is approved until you explicitly confirm.
      </p>
      <div className="mt-8">
        <BulkApproveForm accessToken={accessToken} uploads={uploads} />
      </div>
    </main>
  );
}
