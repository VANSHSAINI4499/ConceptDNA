"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import type { JobStatus, Upload } from "@conceptdna/shared-types";
import {
  createUploadWithProgress,
  getUpload,
  listAnswerKeyJobs,
  listClassificationJobs,
  listValidationJobs,
} from "@/lib/api";
import Badge from "@/components/Badge";
import Button from "@/components/Button";

type StageStatus = "not_started" | JobStatus;

const STAGE_LABEL: Record<StageStatus, string> = {
  not_started: "not started",
  queued: "queued",
  running: "running",
  paused: "paused",
  succeeded: "done",
  failed: "failed",
  cancelled: "cancelled",
};

const STAGE_TONE: Record<StageStatus, "neutral" | "signal" | "helix"> = {
  not_started: "neutral",
  queued: "neutral",
  running: "signal",
  paused: "signal",
  succeeded: "helix",
  failed: "signal",
  cancelled: "neutral",
};

const IN_FLIGHT: JobStatus[] = ["queued", "running"];
// Safety net for a real race: a stage's job row is created by the PRIOR
// stage's own Celery task, a moment after that prior stage's status is
// already committed as "succeeded" — a poll landing in that gap sees
// "succeeded" then "not_started" and must not mistake that for "nothing
// more is coming." Capped so a page that genuinely never chains further
// (e.g. a flag turned off) doesn't poll forever.
const MAX_POLL_ATTEMPTS = 60; // ~3 minutes at the 3s poll interval below

interface FileState {
  id: string;
  file: File;
  progress: number; // 0-1, while uploading
  phase: "pending" | "uploading" | "processing" | "done" | "error";
  error: string | null;
  upload: Upload | null;
  extraction: StageStatus;
  classification: StageStatus;
  answerKey: StageStatus;
  validation: StageStatus;
  pollAttempts: number;
}

function initialFileState(file: File): FileState {
  return {
    id: `${file.name}-${file.size}-${file.lastModified}`,
    file,
    progress: 0,
    phase: "pending",
    error: null,
    upload: null,
    extraction: "not_started",
    classification: "not_started",
    answerKey: "not_started",
    validation: "not_started",
    pollAttempts: 0,
  };
}

// True once some stage before the last has reached a terminal status other
// than "succeeded" — nothing further in the chain will ever start.
function isChainBroken(fs: FileState): boolean {
  return [fs.extraction, fs.classification, fs.answerKey].some(
    (s) => s !== "not_started" && !IN_FLIGHT.includes(s as JobStatus) && s !== "succeeded",
  );
}

function isSettled(fs: FileState): boolean {
  const stages = [fs.extraction, fs.classification, fs.answerKey, fs.validation];
  if (stages.some((s) => IN_FLIGHT.includes(s as JobStatus))) return false;
  if (isChainBroken(fs)) return true;
  // Not broken and nothing in flight — for this to really be "done" rather
  // than "waiting for the next stage's job row to appear," every stage must
  // have actually reached "succeeded". Otherwise keep waiting, up to the cap.
  return stages.every((s) => s === "succeeded") || fs.pollAttempts >= MAX_POLL_ATTEMPTS;
}

export default function MultiUploadForm({ accessToken }: { accessToken: string }) {
  const router = useRouter();
  const [files, setFiles] = useState<FileState[]>([]);
  const [running, setRunning] = useState(false);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const redirectedRef = useRef(false);

  function handleSelect(e: React.ChangeEvent<HTMLInputElement>) {
    const selected = Array.from(e.target.files ?? []);
    setFiles(selected.map(initialFileState));
  }

  function updateFile(id: string, patch: Partial<FileState>) {
    setFiles((prev) => prev.map((f) => (f.id === id ? { ...f, ...patch } : f)));
  }

  async function pollFile(fs: FileState) {
    if (!fs.upload) return;
    const uploadId = fs.upload.id;
    const [upload, classificationJobs, answerKeyJobs, validationJobs] = await Promise.all([
      getUpload(accessToken, uploadId),
      listClassificationJobs(accessToken, uploadId),
      listAnswerKeyJobs(accessToken, uploadId),
      listValidationJobs(accessToken, uploadId),
    ]);
    const extraction: StageStatus = upload.jobs[0]?.status ?? "not_started";
    const classification: StageStatus = classificationJobs[0]?.status ?? "not_started";
    const answerKey: StageStatus = answerKeyJobs[0]?.status ?? "not_started";
    const validation: StageStatus = validationJobs[0]?.status ?? "not_started";
    updateFile(fs.id, {
      upload,
      extraction,
      classification,
      answerKey,
      validation,
      phase: "processing",
      pollAttempts: fs.pollAttempts + 1,
    });
  }

  // Poll every in-flight file every 3s; stop once every file has settled
  // (each stage either never started or reached a terminal status).
  useEffect(() => {
    if (pollRef.current) clearInterval(pollRef.current);
    const anyProcessing = files.some((f) => f.phase === "processing" && !isSettled(f));
    if (!anyProcessing) return;

    pollRef.current = setInterval(() => {
      setFiles((current) => {
        for (const f of current) {
          if (f.phase === "processing" && !isSettled(f)) {
            pollFile(f).catch(() => {
              // Transient network hiccup — the next poll tick retries.
            });
          }
        }
        return current;
      });
    }, 3000);
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [files]);

  // Once every selected file has fully settled, and there was only one,
  // move straight to its detail page.
  useEffect(() => {
    if (redirectedRef.current || files.length !== 1) return;
    const [only] = files;
    if (only.phase === "processing" && isSettled(only) && only.upload) {
      redirectedRef.current = true;
      router.push(`/admin/uploads/${only.upload.id}`);
    }
  }, [files, router]);

  async function handleUpload() {
    setRunning(true);
    await Promise.all(
      files.map(async (fs) => {
        updateFile(fs.id, { phase: "uploading" });
        try {
          const upload = await createUploadWithProgress(accessToken, fs.file, (fraction) =>
            updateFile(fs.id, { progress: fraction }),
          );
          updateFile(fs.id, {
            phase: "processing",
            upload,
            extraction: upload.jobs[0]?.status ?? "not_started",
          });
        } catch (err) {
          updateFile(fs.id, {
            phase: "error",
            error: err instanceof Error ? err.message : "Upload failed.",
          });
        }
      }),
    );
    setRunning(false);
  }

  const allSelected = files.length > 0;
  const anySettledMultiple = files.length > 1 && files.every((f) => f.phase !== "pending" && (f.phase !== "processing" || isSettled(f)));

  return (
    <div>
      <label className="block">
        <span className="text-sm text-ink-60">PDF files (one or more)</span>
        <input
          type="file"
          multiple
          accept="application/pdf"
          onChange={handleSelect}
          disabled={running}
          className="mt-1 block text-sm text-ink-60"
        />
      </label>

      {allSelected && (
        <Button className="mt-4" onClick={handleUpload} loading={running} disabled={running}>
          Upload {files.length} file{files.length > 1 ? "s" : ""}
        </Button>
      )}

      <ul className="mt-6 space-y-4">
        {files.map((fs) => (
          <li key={fs.id} className="rounded border border-ink-60/20 p-4 text-sm">
            <div className="flex items-center justify-between">
              <span className="font-medium">{fs.file.name}</span>
              {fs.upload && (
                <Link href={`/admin/uploads/${fs.upload.id}`} className="text-xs text-helix underline">
                  View details →
                </Link>
              )}
            </div>

            {fs.phase === "uploading" && (
              <div className="mt-2">
                <div className="h-1.5 w-full rounded bg-ink-60/15">
                  <div
                    className="h-1.5 rounded bg-helix transition-all"
                    style={{ width: `${Math.round(fs.progress * 100)}%` }}
                  />
                </div>
                <span className="mt-1 block font-mono text-xs text-ink-60">
                  {Math.round(fs.progress * 100)}%
                </span>
              </div>
            )}

            {fs.phase === "error" && <p className="mt-2 text-signal">{fs.error}</p>}

            {(fs.phase === "processing" || fs.phase === "done") && (
              <div className="mt-3 flex flex-wrap gap-2">
                {(
                  [
                    ["Extraction", fs.extraction],
                    ["Classification", fs.classification],
                    ["Answer Key", fs.answerKey],
                    ["Validation", fs.validation],
                  ] as const
                ).map(([label, status]) => (
                  <div key={label} className="flex items-center gap-1.5">
                    <span className="text-ink-60">{label}</span>
                    <Badge tone={STAGE_TONE[status]}>{STAGE_LABEL[status]}</Badge>
                  </div>
                ))}
              </div>
            )}
          </li>
        ))}
      </ul>

      {anySettledMultiple && (
        <p className="mt-4 text-sm text-ink-60">
          All uploads have finished processing — use &quot;View details&quot; above to review each.
        </p>
      )}
    </div>
  );
}
