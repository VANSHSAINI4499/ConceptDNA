import Link from "next/link";
import { requireAdmin } from "@/lib/require-admin";
import { listUploads } from "@/lib/api";
import Badge from "@/components/Badge";
import Button from "@/components/Button";

const STATUS_TONE = {
  uploaded: "neutral",
  processing: "signal",
  extracted: "helix",
  failed: "signal",
} as const;

export default async function AdminHomePage() {
  const { accessToken } = await requireAdmin();
  const uploads = await listUploads(accessToken);

  return (
    <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-12">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-serif text-xl">Admin</h1>
          <p className="mt-1 text-sm text-ink-60">Question-paper uploads and extraction jobs.</p>
        </div>
        <div className="flex items-center gap-4 text-sm">
          <Link href="/admin/questions" className="text-helix underline">
            Review queue →
          </Link>
          <Link href="/admin/bulk-approve" className="text-helix underline">
            Bulk approve →
          </Link>
          <Link href="/admin/upload">
            <Button>Upload PDFs</Button>
          </Link>
        </div>
      </div>

      <table className="mt-8 w-full text-left text-sm">
        <thead>
          <tr className="border-b border-ink-60/20 text-ink-60">
            <th className="py-2 font-normal">Filename</th>
            <th className="py-2 font-normal">Status</th>
            <th className="py-2 font-normal">Pages</th>
            <th className="py-2 font-normal">Uploaded</th>
          </tr>
        </thead>
        <tbody>
          {uploads.length === 0 && (
            <tr>
              <td colSpan={4} className="py-6 text-ink-60">
                No uploads yet.
              </td>
            </tr>
          )}
          {uploads.map((u) => (
            <tr key={u.id} className="border-b border-ink-60/10">
              <td className="py-2">
                <Link href={`/admin/uploads/${u.id}`} className="text-helix underline">
                  {u.filename}
                </Link>
              </td>
              <td className="py-2">
                <Badge tone={STATUS_TONE[u.status]}>{u.status}</Badge>
              </td>
              <td className="py-2 font-mono text-ink-60">{u.page_count ?? "—"}</td>
              <td className="py-2 text-ink-60">{new Date(u.created_at).toLocaleString("en-US")}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </main>
  );
}
