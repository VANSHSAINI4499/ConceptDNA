"use client";

import { useState } from "react";
import Button from "@/components/Button";
import { downloadAttemptReportPdf } from "@/lib/api";

// Shared by the result page (Phase 9) and Test History (Phase 10) — each
// test's PDF is downloaded independently by its own attemptId, so reusing
// this one component per row/page is just a UI convenience, not shared state.
export default function DownloadReportButton({
  accessToken,
  attemptId,
  label = "Download Report PDF",
  variant = "secondary",
}: {
  accessToken: string;
  attemptId: string;
  label?: string;
  variant?: "secondary" | "ghost";
}) {
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleDownload() {
    setDownloading(true);
    setError(null);
    try {
      const { blob, filename } = await downloadAttemptReportPdf(accessToken, attemptId);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Couldn't download the report. Please try again.");
    } finally {
      setDownloading(false);
    }
  }

  return (
    <div>
      <Button variant={variant} size="sm" onClick={handleDownload} disabled={downloading}>
        {downloading ? "Preparing…" : label}
      </Button>
      {error && <p className="mt-1.5 text-xs text-red-600">{error}</p>}
    </div>
  );
}
