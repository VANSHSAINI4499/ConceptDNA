import Link from "next/link";
import { requireAdmin } from "@/lib/require-admin";
import MultiUploadForm from "./multi-upload-form";

export default async function UploadPage() {
  const { accessToken } = await requireAdmin();

  return (
    <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-12">
      <Link href="/admin/uploads" className="text-sm text-helix underline">
        ← Uploads
      </Link>

      <h1 className="mt-4 font-serif text-xl">Upload question papers</h1>
      <p className="mt-1 text-sm text-ink-60">
        One or more PDFs. Each runs the full pipeline automatically — extraction, classification,
        answer key generation, then validation — no further clicks needed.
      </p>

      <div className="mt-8">
        <MultiUploadForm accessToken={accessToken} />
      </div>
    </main>
  );
}
