import Link from "next/link";
import { requireAdmin } from "@/lib/require-admin";
import { listUploads } from "@/lib/api";
import type { Upload } from "@conceptdna/shared-types";
import Badge from "@/components/Badge";
import Button from "@/components/Button";
import PageHeader from "@/components/admin/PageHeader";
import AdminDataTable, { type AdminDataTableColumn } from "@/components/admin/AdminDataTable";
import { FileTextIcon } from "@/components/Icons";

const STATUS_TONE = {
  uploaded: "neutral",
  processing: "signal",
  extracted: "helix",
  failed: "signal",
} as const;

const COLUMNS: AdminDataTableColumn<Upload>[] = [
  {
    key: "filename",
    header: "Filename",
    render: (u) => (
      <Link href={`/admin/uploads/${u.id}`} className="text-helix font-medium hover:underline">
        {u.filename}
      </Link>
    ),
  },
  { key: "status", header: "Status", render: (u) => <Badge tone={STATUS_TONE[u.status]}>{u.status}</Badge> },
  { key: "pages", header: "Pages", render: (u) => <span className="font-mono text-ink-60">{u.page_count ?? "—"}</span> },
  {
    key: "uploaded",
    header: "Uploaded",
    render: (u) => <span className="text-ink-60">{new Date(u.created_at).toLocaleString("en-US")}</span>,
  },
];

export default async function UploadsPage() {
  const { accessToken } = await requireAdmin();
  const uploads = await listUploads(accessToken);
  const sorted = [...uploads].sort(
    (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime(),
  );

  return (
    <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-12">
      <PageHeader
        title="Uploads"
        subtitle="Every question-paper PDF uploaded, most recent first."
        actions={
          <Link href="/admin/upload">
            <Button>Upload PDFs</Button>
          </Link>
        }
      />

      <div className="mt-8">
        <AdminDataTable
          columns={COLUMNS}
          rows={sorted}
          rowKey={(u) => u.id}
          emptyTitle="No uploads yet"
          emptyDescription="Upload a question-paper PDF to start the extraction pipeline."
          emptyIcon={<FileTextIcon size={24} />}
        />
      </div>
    </main>
  );
}
