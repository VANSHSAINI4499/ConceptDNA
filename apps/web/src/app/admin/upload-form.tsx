"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { createUpload } from "@/lib/api";
import Button from "@/components/Button";

export default function UploadForm({ accessToken }: { accessToken: string }) {
  const router = useRouter();
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!file) return;
    setError(null);
    setSubmitting(true);
    try {
      await createUpload(accessToken, file);
      setFile(null);
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload could not be completed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="flex items-center gap-3">
      <input
        required
        type="file"
        accept="application/pdf"
        onChange={(e) => setFile(e.target.files?.[0] ?? null)}
        className="text-sm text-ink-60"
      />
      <Button type="submit" loading={submitting} disabled={!file}>
        Upload PDF
      </Button>
      {error && <span className="text-sm text-signal">{error}</span>}
    </form>
  );
}
