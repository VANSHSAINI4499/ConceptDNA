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

function formatBytes(bytes: number): string {
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function MultiUploadForm({ accessToken }: { accessToken: string }) {
  const router = useRouter();
  const [files, setFiles] = useState<FileState[]>([]);
  const [running, setRunning] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [rejected, setRejected] = useState<string[]>([]);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const redirectedRef = useRef(false);
  const inputRef = useRef<HTMLInputElement | null>(null);

  function updateFile(id: string, patch: Partial<FileState>) {
    setFiles((prev) => prev.map((f) => (f.id === id ? { ...f, ...patch } : f)));
  }

  // Adds newly picked/dropped files to whatever's already queued (rather
  // than replacing the selection) and de-dupes by name+size+lastModified —
  // picking or dragging the same file twice is a no-op, not a duplicate row.
  function addFiles(incoming: File[]) {
    const pdfs = incoming.filter((f) => f.type === "application/pdf" || f.name.toLowerCase().endsWith(".pdf"));
    const bad = incoming.filter((f) => !pdfs.includes(f));
    setRejected(bad.map((f) => f.name));

    setFiles((prev) => {
      const existingIds = new Set(prev.map((f) => f.id));
      const additions = pdfs.map(initialFileState).filter((f) => !existingIds.has(f.id));
      return [...prev, ...additions];
    });
  }

  function removeFile(id: string) {
    setFiles((prev) => prev.filter((f) => f.id !== id));
  }

  function handleSelect(e: React.ChangeEvent<HTMLInputElement>) {
    addFiles(Array.from(e.target.files ?? []));
    e.target.value = ""; // allow re-picking the same file after a remove
  }

  function handleDrop(e: React.DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setDragActive(false);
    if (running) return;
    addFiles(Array.from(e.dataTransfer.files ?? []));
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

  async function uploadOne(fs: FileState) {
    updateFile(fs.id, { phase: "uploading", error: null, progress: 0 });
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
  }

  async function handleUpload() {
    setRunning(true);
    await Promise.all(files.filter((fs) => fs.phase === "pending").map(uploadOne));
    setRunning(false);
  }

  async function handleRetry(fs: FileState) {
    setRunning(true);
    await uploadOne(fs);
    setRunning(false);
  }

  const pendingCount = files.filter((fs) => fs.phase === "pending").length;
  const anySettledMultiple = files.length > 1 && files.every((f) => f.phase !== "pending" && (f.phase !== "processing" || isSettled(f)));

  return (
    <div>
      <div
        role="button"
        tabIndex={0}
        onClick={() => !running && inputRef.current?.click()}
        onKeyDown={(e) => {
          if ((e.key === "Enter" || e.key === " ") && !running) inputRef.current?.click();
        }}
        onDragOver={(e) => {
          e.preventDefault();
          if (!running) setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={handleDrop}
        className={`flex flex-col items-center justify-center rounded-lg border-2 border-dashed px-6 py-10 text-center transition-colors ${
          running
            ? "cursor-not-allowed border-ink-60/20 opacity-60"
            : dragActive
              ? "cursor-pointer border-helix bg-helix/5"
              : "cursor-pointer border-ink-60/30 hover:border-helix/60 hover:bg-helix/[0.03]"
        }`}
      >
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          className={`h-8 w-8 ${dragActive ? "text-helix" : "text-ink-60"}`}
          fill="none"
          stroke="currentColor"
          strokeWidth={1.5}
        >
          <path strokeLinecap="round" strokeLinejoin="round" d="M12 16V4m0 0 4 4m-4-4-4 4" />
          <path strokeLinecap="round" strokeLinejoin="round" d="M4 16v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3" />
        </svg>
        <p className="mt-3 text-sm">
          <span className="font-medium text-helix">Click to browse</span>{" "}
          <span className="text-ink-60">or drag PDF question papers here</span>
        </p>
        <p className="mt-1 text-xs text-ink-60">One or more files. Each runs the full pipeline automatically.</p>
        <input
          ref={inputRef}
          type="file"
          multiple
          accept="application/pdf"
          onChange={handleSelect}
          disabled={running}
          className="sr-only"
        />
      </div>

      {rejected.length > 0 && (
        <p className="mt-2 text-xs text-signal">
          Skipped (not a PDF): {rejected.join(", ")}
        </p>
      )}

      {pendingCount > 0 && (
        <Button className="mt-4" onClick={handleUpload} loading={running} disabled={running}>
          Upload {pendingCount} file{pendingCount > 1 ? "s" : ""}
        </Button>
      )}

      <ul className="mt-6 space-y-4">
        {files.map((fs) => (
          <li key={fs.id} className="rounded border border-ink-60/20 p-4 text-sm">
            <div className="flex items-center justify-between gap-3">
              <div className="min-w-0">
                <span className="block truncate font-medium">{fs.file.name}</span>
                <span className="text-xs text-ink-60">{formatBytes(fs.file.size)}</span>
              </div>
              <div className="flex shrink-0 items-center gap-3">
                {fs.upload && (
                  <Link href={`/admin/uploads/${fs.upload.id}`} className="text-xs text-helix underline">
                    View details →
                  </Link>
                )}
                {fs.phase === "pending" && (
                  <button
                    type="button"
                    onClick={() => removeFile(fs.id)}
                    aria-label={`Remove ${fs.file.name}`}
                    className="text-xs text-ink-60 underline hover:text-signal"
                  >
                    Remove
                  </button>
                )}
                {fs.phase === "error" && (
                  <Button variant="secondary" onClick={() => handleRetry(fs)} disabled={running}>
                    Retry
                  </Button>
                )}
              </div>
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
              <>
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
                {fs.upload?.jobs[0] && (fs.upload.page_count || fs.upload.jobs[0].questions_extracted > 0) && (
                  <p className="mt-2 font-mono text-xs text-ink-60">
                    {fs.upload.page_count != null ? `${fs.upload.page_count} pages` : null}
                    {fs.upload.page_count != null && fs.upload.jobs[0].questions_extracted > 0 ? " · " : null}
                    {fs.upload.jobs[0].questions_extracted > 0
                      ? `${fs.upload.jobs[0].questions_extracted} questions extracted`
                      : null}
                  </p>
                )}
              </>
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
