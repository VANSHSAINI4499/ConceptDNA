"use client";

import { useEffect, useRef, useState } from "react";
import type { ClassificationJob } from "@conceptdna/shared-types";
import { createClassificationJob, getClassificationJob, listClassificationJobs } from "@/lib/api";
import Button from "@/components/Button";

export default function ClassificationPanel({
  accessToken,
  uploadId,
  initialJobs,
}: {
  accessToken: string;
  uploadId: string;
  initialJobs: ClassificationJob[];
}) {
  const [jobs, setJobs] = useState(initialJobs);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const activeJob = jobs.find((j) => j.status === "queued" || j.status === "running");

  // Poll while a job is actually in flight; stop as soon as it's done so
  // this doesn't poll forever on an idle upload page.
  useEffect(() => {
    if (!activeJob) {
      if (pollRef.current) clearInterval(pollRef.current);
      return;
    }
    pollRef.current = setInterval(async () => {
      const updated = await getClassificationJob(accessToken, activeJob.id);
      setJobs((prev) => prev.map((j) => (j.id === updated.id ? updated : j)));
    }, 2000);
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeJob?.id, activeJob?.status]);

  async function handleStart() {
    setError(null);
    setStarting(true);
    try {
      const job = await createClassificationJob(accessToken, uploadId);
      setJobs((prev) => [job, ...prev]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start classification.");
    } finally {
      setStarting(false);
    }
  }

  async function refresh() {
    setJobs(await listClassificationJobs(accessToken, uploadId));
  }

  return (
    <div>
      <div className="flex items-center gap-3">
        <Button onClick={handleStart} loading={starting} disabled={!!activeJob}>
          Run classification
        </Button>
        <Button variant="secondary" onClick={refresh}>
          Refresh
        </Button>
        {error && <span className="text-sm text-signal">{error}</span>}
      </div>

      {jobs.length === 0 && <p className="mt-3 text-sm text-ink-60">No classification jobs yet.</p>}

      <ul className="mt-3 space-y-2 text-sm">
        {jobs.map((j) => (
          <li key={j.id} className="rounded border border-ink-60/20 px-3 py-2">
            <div className="flex items-center justify-between">
              <span className="font-mono">{j.status}</span>
              <span className="text-ink-60">{new Date(j.created_at).toLocaleString("en-US")}</span>
            </div>
            <div className="mt-1 text-ink-60">
              {j.questions_done}/{j.questions_total ?? "?"} done · {j.questions_remaining} remaining ·{" "}
              {j.questions_failed} failed · {j.questions_retried} retried
            </div>
            {j.error_message && <div className="mt-1 text-signal">{j.error_message}</div>}
          </li>
        ))}
      </ul>
    </div>
  );
}
