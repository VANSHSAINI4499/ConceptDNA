"use client";

import { useEffect, useRef, useState } from "react";
import type {
  QuestionPaperExtractionEngine,
  QuestionPaperIngestionJob,
  QuestionPaperIngestionJobStatus,
} from "@conceptdna/shared-types";
import { ApiError, createQuestionPaperIngestionWithProgress, getQuestionPaperIngestionJob } from "@/lib/api";
import Badge from "@/components/Badge";
import Button from "@/components/Button";

const STANDARDS = ["11th", "12th", "dropper"] as const;

// LOCAL_EXTRACTION_PIPELINE.md Phase 14 — the admin explicitly picks which
// extraction engine runs this job; "local" (OCR/ML, no Gemini call) is the
// default, "gemini" uses the existing, preserved Gemini Vision pipeline.
const ENGINES: { value: QuestionPaperExtractionEngine; label: string }[] = [
  { value: "local", label: "Local ML/OCR" },
  { value: "gemini", label: "Gemini Vision" },
];

// LOCAL_EXTRACTION_PIPELINE.md Phase 10/11 — "partial" (some pages of a
// local-engine run failed, others didn't) is real and distinct from
// "succeeded"/"failed".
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

type Phase = "idle" | "uploading" | "processing" | "done" | "error";

function formatBytes(bytes: number): string {
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function QuestionPaperUploadForm({ accessToken }: { accessToken: string }) {
  const [questionPdf, setQuestionPdf] = useState<File | null>(null);
  const [solutionPdf, setSolutionPdf] = useState<File | null>(null);
  const [standard, setStandard] = useState<(typeof STANDARDS)[number]>("11th");
  const [engine, setEngine] = useState<QuestionPaperExtractionEngine>("local");
  const [phase, setPhase] = useState<Phase>("idle");
  const [progress, setProgress] = useState(0);
  const [job, setJob] = useState<QuestionPaperIngestionJob | null>(null);
  const [error, setError] = useState<{ message: string; field: string | null; reasons?: string[] } | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    if (pollRef.current) clearInterval(pollRef.current);
    if (!job || !IN_FLIGHT.includes(job.status)) return;

    pollRef.current = setInterval(async () => {
      try {
        const latest = await getQuestionPaperIngestionJob(accessToken, job.id);
        setJob(latest);
        if (!IN_FLIGHT.includes(latest.status)) setPhase("done");
      } catch {
        // transient network hiccup — the next tick retries
      }
    }, 3000);
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [job?.id, job?.status]);

  function pickPdf(files: FileList | null): File | null {
    const file = files?.[0];
    if (!file) return null;
    if (file.type !== "application/pdf" && !file.name.toLowerCase().endsWith(".pdf")) return null;
    return file;
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!questionPdf || !solutionPdf) return;
    setError(null);
    setPhase("uploading");
    setProgress(0);
    try {
      const created = await createQuestionPaperIngestionWithProgress(
        accessToken,
        questionPdf,
        solutionPdf,
        standard,
        setProgress,
        engine,
      );
      setJob(created);
      setPhase("processing");
    } catch (err) {
      setPhase("error");
      if (err instanceof ApiError) {
        setError({ message: err.message, field: err.field ?? null, reasons: err.reasons });
      } else {
        setError({ message: "Upload failed.", field: null });
      }
    }
  }

  function reset() {
    setQuestionPdf(null);
    setSolutionPdf(null);
    setJob(null);
    setError(null);
    setPhase("idle");
    setProgress(0);
  }

  const running = phase === "uploading" || phase === "processing";
  const canSubmit = questionPdf && solutionPdf && phase !== "uploading" && phase !== "processing";

  return (
    <form onSubmit={handleSubmit} className="space-y-5">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <label className="block text-sm">
          <span className="mb-1 block font-medium text-ink">Question paper PDF</span>
          <input
            type="file"
            accept="application/pdf"
            disabled={running}
            onChange={(e) => setQuestionPdf(pickPdf(e.target.files))}
            className="block w-full text-xs file:mr-3 file:rounded-md file:border file:border-ink-60/30 file:bg-paper file:px-3 file:py-1.5 file:text-xs file:font-medium hover:file:border-helix/60"
          />
          {questionPdf && (
            <span className="mt-1 block text-xs text-ink-60">
              {questionPdf.name} · {formatBytes(questionPdf.size)}
            </span>
          )}
        </label>

        <label className="block text-sm">
          <span className="mb-1 block font-medium text-ink">Answer key / solutions PDF</span>
          <input
            type="file"
            accept="application/pdf"
            disabled={running}
            onChange={(e) => setSolutionPdf(pickPdf(e.target.files))}
            className="block w-full text-xs file:mr-3 file:rounded-md file:border file:border-ink-60/30 file:bg-paper file:px-3 file:py-1.5 file:text-xs file:font-medium hover:file:border-helix/60"
          />
          {solutionPdf && (
            <span className="mt-1 block text-xs text-ink-60">
              {solutionPdf.name} · {formatBytes(solutionPdf.size)}
            </span>
          )}
        </label>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <label className="block text-sm">
          <span className="mb-1 block font-medium text-ink">Standard</span>
          <select
            value={standard}
            disabled={running}
            onChange={(e) => setStandard(e.target.value as (typeof STANDARDS)[number])}
            className={`w-full max-w-[10rem] rounded-md border px-3 py-1.5 text-sm ${
              error?.field === "standard" ? "border-signal" : "border-ink-60/30"
            }`}
          >
            {STANDARDS.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </label>

        <label className="block text-sm">
          <span className="mb-1 block font-medium text-ink">Extraction engine</span>
          <select
            value={engine}
            disabled={running}
            onChange={(e) => setEngine(e.target.value as QuestionPaperExtractionEngine)}
            className={`w-full max-w-[12rem] rounded-md border px-3 py-1.5 text-sm ${
              error?.field === "engine" ? "border-signal" : "border-ink-60/30"
            }`}
          >
            {ENGINES.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </label>
      </div>

      {phase === "idle" || phase === "error" ? (
        <Button type="submit" disabled={!canSubmit}>
          Upload pair
        </Button>
      ) : null}

      {phase === "uploading" && (
        <div>
          <div className="h-1.5 w-full rounded bg-ink-60/15">
            <div className="h-1.5 rounded bg-helix transition-all" style={{ width: `${Math.round(progress * 100)}%` }} />
          </div>
          <span className="mt-1 block font-mono text-xs text-ink-60">Uploading… {Math.round(progress * 100)}%</span>
        </div>
      )}

      {error && (
        <div className="rounded border border-signal/30 bg-signal/5 p-3 text-sm text-signal">
          {error.message}
          {error.field && <span className="ml-1 text-xs opacity-80">(field: {error.field})</span>}
          {error.reasons && error.reasons.length > 0 && (
            <ul className="mt-2 list-disc space-y-0.5 pl-5 text-xs opacity-90">
              {error.reasons.map((r, i) => (
                <li key={i}>{r}</li>
              ))}
            </ul>
          )}
        </div>
      )}

      {job && (phase === "processing" || phase === "done") && (
        <div className="rounded border border-ink-60/20 p-4 text-sm">
          <div className="flex items-center justify-between">
            <span className="font-medium">Ingestion job</span>
            <Badge tone={STATUS_TONE[job.status]}>{job.status}</Badge>
          </div>

          <p className="mt-1 font-mono text-xs text-ink-60">
            Engine: {ENGINES.find((opt) => opt.value === job.extraction_engine)?.label ?? job.extraction_engine}
          </p>

          {(job.status === "failed" || job.status === "partial") && job.error_message && (
            <p className="mt-2 text-signal">{job.error_message}</p>
          )}

          {job.page_count !== null && (
            <p className="mt-2 font-mono text-xs text-ink-60">
              {job.pages_done ?? 0}/{job.page_count} pages processed
              {job.current_stage ? ` — ${job.current_stage}` : ""}
            </p>
          )}

          {job.report && (
            <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-1 text-xs">
              {job.report.total_questions != null && (
                <>
                  <dt className="text-ink-60">Questions</dt>
                  <dd className="font-mono">{job.report.total_questions}</dd>
                </>
              )}
              {job.report.subjects && (
                <>
                  <dt className="text-ink-60">Subjects</dt>
                  <dd className="font-mono">{job.report.subjects.join(", ")}</dd>
                </>
              )}
              {job.report.answers_mapped != null && (
                <>
                  <dt className="text-ink-60">Answers mapped</dt>
                  <dd className="font-mono">{job.report.answers_mapped}</dd>
                </>
              )}
              {job.report.needs_review != null && (
                <>
                  <dt className="text-ink-60">Needs review</dt>
                  <dd className="font-mono">{job.report.needs_review}</dd>
                </>
              )}
            </dl>
          )}

          {phase === "done" && (
            <Button className="mt-4" variant="secondary" onClick={reset} type="button">
              Upload another pair
            </Button>
          )}
        </div>
      )}
    </form>
  );
}
