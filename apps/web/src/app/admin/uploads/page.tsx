import Link from "next/link";
import { requireAdmin } from "@/lib/require-admin";
import { listUploads } from "@/lib/api";
import Badge from "@/components/Badge";
import Button from "@/components/Button";
import { Card } from "@/components/Card";

const STATUS_TONE = {
  uploaded: "neutral",
  processing: "signal",
  extracted: "helix",
  failed: "signal",
} as const;

export default async function UploadsPage() {
  const { accessToken } = await requireAdmin();
  const uploads = await listUploads(accessToken);
  const sorted = [...uploads].sort(
    (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime(),
  );

  return (
    <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-12">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-serif text-xl text-ink">Uploads</h1>
          <p className="mt-1 text-sm text-ink-60">Every question-paper PDF uploaded, most recent first.</p>
        </div>
        <Link href="/admin/upload">
          <Button>Upload PDFs</Button>
        </Link>
      </div>

      <Card padding="none" className="mt-8 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-ink-60/15 bg-paper-muted/50 text-ink-60 font-mono text-xs">
                <th className="py-3 px-6 font-normal">Filename</th>
                <th className="py-3 font-normal">Status</th>
                <th className="py-3 font-normal">Pages</th>
                <th className="py-3 px-6 font-normal">Uploaded</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-ink-60/10">
              {sorted.length === 0 && (
                <tr>
                  <td colSpan={4} className="py-6 px-6 text-ink-60">
                    No uploads yet.
                  </td>
                </tr>
              )}
              {sorted.map((u) => (
                <tr key={u.id} className="hover:bg-ink-60/5 transition-colors">
                  <td className="py-3 px-6">
                    <Link href={`/admin/uploads/${u.id}`} className="text-helix font-medium hover:underline">
                      {u.filename}
                    </Link>
                  </td>
                  <td className="py-3">
                    <Badge tone={STATUS_TONE[u.status]}>{u.status}</Badge>
                  </td>
                  <td className="py-3 font-mono text-ink-60">{u.page_count ?? "—"}</td>
                  <td className="py-3 px-6 text-ink-60">{new Date(u.created_at).toLocaleString("en-US")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </main>
  );
}
