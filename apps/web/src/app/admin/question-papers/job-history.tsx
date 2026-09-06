"use client";

import { useEffect, useRef, useState } from "react";
import type { QuestionPaperIngestionJob, QuestionPaperIngestionJobStatus } from "@conceptdna/shared-types";
import { ApiError, listQuestionPaperIngestionJobs, retryQuestionPaperIngestion } from "@/lib/api";
import Badge from "@/components/Badge";
import Button from "@/components/Button";
import { Card, CardHeader, CardTitle } from "@/components/Card";

// LOCAL_EXTRACTION_PIPELINE.md Phase 10/11 — "partial" (some pages of a
// local-engine run failed, others didn't) is a real, distinct outcome from
// "succeeded"/"failed", not a rename of either.
const STATUS_TONE: Record<QuestionPaperIngestionJobStatus, "neutral" | "signal" | "helix"> = {
  queued: "neutral",
  running: "signal",
  paused: "signal",
  succeeded: "helix",
  partial: "signal",
  failed: "signal",
  cancelled: "neutral",
};

const IN_FLIGHT: QuestionPaperIngestionJobStatus[] = ["queued", "running", "paused"];

export default function JobHistory({
  initialJobs,
  accessToken,
}: {
  initialJobs: QuestionPaperIngestionJob[];
  accessToken: string;
}) {
  const [jobs, setJobs] = useState(initialJobs);
  const [retryingId, setRetryingId] = useState<string | null>(null);
  const [retryError, setRetryError] = useState<string | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  async function handleRetry(jobId: string) {
    setRetryError(null);
    setRetryingId(jobId);
    try {
      const newJob = await retryQuestionPaperIngestion(accessToken, jobId);
      setJobs((prev) => [newJob, ...prev]);
    } catch (err) {
      setRetryError(err instanceof ApiError ? err.message : "Could not retry this job.");
    } finally {
      setRetryingId(null);
    }
  }

  useEffect(() => {
    if (pollRef.current) clearInterval(pollRef.current);
    if (!jobs.some((j) => IN_FLIGHT.includes(j.status))) return;

    pollRef.current = setInterval(async () => {
      try {
        setJobs(await listQuestionPaperIngestionJobs(accessToken));
      } catch {
        // transient network hiccup — the next tick retries
      }
    }, 5000);
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [jobs]);

  return (
    <Card padding="none" className="overflow-hidden">
      <div className="px-6 pt-6 pb-4">
        <CardHeader>
          <CardTitle as="h3" className="text-base">Past ingestion jobs</CardTitle>
        </CardHeader>
      </div>
      {retryError && <p className="px-6 pb-2 text-xs text-signal">{retryError}</p>}
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-ink-60/15 text-ink-60 font-mono text-xs">
            <th className="py-2 px-6 font-normal">Status</th>
            <th className="py-2 font-normal">Questions</th>
            <th className="py-2 px-6 font-normal">Created</th>
            <th className="py-2 px-6 font-normal" />
          </tr>
        </thead>
        <tbody className="divide-y divide-ink-60/10">
          {jobs.length === 0 && (
            <tr>
              <td colSpan={4} className="py-6 px-6 text-ink-60">
                No question-paper ingestion jobs yet.
              </td>
            </tr>
          )}
          {jobs.map((j) => (
            <tr key={j.id}>
              <td className="py-3 px-6">
                <Badge tone={STATUS_TONE[j.status]}>{j.status}</Badge>
                {(j.status === "failed" || j.status === "partial") && j.error_message && (
                  <span className="ml-2 text-xs text-signal">{j.error_message}</span>
                )}
                {j.page_count !== null && (
                  <span className="ml-2 text-xs text-ink-60">
                    {j.pages_done ?? 0}/{j.page_count} pages
                  </span>
                )}
              </td>
              <td className="py-3 font-mono text-ink-60">{j.report?.total_questions ?? "—"}</td>
              <td className="py-3 px-6 text-ink-60">{new Date(j.created_at).toLocaleString("en-US")}</td>
              <td className="py-3 px-6">
                {(j.status === "failed" || j.status === "partial") && (
                  <Button
                    variant="secondary"
                    size="xs"
                    loading={retryingId === j.id}
                    onClick={() => void handleRetry(j.id)}
                  >
                    Retry
                  </Button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}
