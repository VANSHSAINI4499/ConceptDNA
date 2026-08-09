"use client";

import { useState } from "react";
import type { BulkApproveResponse, Upload } from "@conceptdna/shared-types";
import { bulkApproveQuestions } from "@/lib/api";
import Button from "@/components/Button";

const inputClass =
  "w-full rounded border border-ink-60/30 bg-paper px-3 py-2 text-sm text-ink outline-none focus:border-helix";

export default function BulkApproveForm({
  accessToken,
  uploads,
}: {
  accessToken: string;
  uploads: Upload[];
}) {
  const [threshold, setThreshold] = useState(0.9);
  const [uploadId, setUploadId] = useState("");
  const [previewing, setPreviewing] = useState(false);
  const [approving, setApproving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [preview, setPreview] = useState<BulkApproveResponse | null>(null);
  // What the current preview was actually run against — if the admin edits
  // threshold/upload afterward, the preview no longer describes what
  // "Approve" would do, so it must be invalidated rather than trusted stale.
  const [previewedFor, setPreviewedFor] = useState<{ threshold: number; uploadId: string } | null>(null);
  const [result, setResult] = useState<BulkApproveResponse | null>(null);

  const stale = previewedFor !== null && (previewedFor.threshold !== threshold || previewedFor.uploadId !== uploadId);
  const canApprove = preview !== null && !stale && preview.count > 0;

  async function handlePreview() {
    setError(null);
    setResult(null);
    setPreviewing(true);
    try {
      const res = await bulkApproveQuestions(accessToken, threshold, true, uploadId || undefined);
      setPreview(res);
      setPreviewedFor({ threshold, uploadId });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not preview.");
      setPreview(null);
      setPreviewedFor(null);
    } finally {
      setPreviewing(false);
    }
  }

  async function handleApprove() {
    setError(null);
    setApproving(true);
    try {
      const res = await bulkApproveQuestions(accessToken, threshold, false, uploadId || undefined);
      setResult(res);
      setPreview(null);
      setPreviewedFor(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not approve.");
    } finally {
      setApproving(false);
    }
  }

  return (
    <div>
      <label className="block text-sm text-ink-60">
        Confidence threshold (0–1)
        <input
          type="number"
          min={0}
          max={1}
          step={0.01}
          value={threshold}
          onChange={(e) => setThreshold(Number(e.target.value))}
          className={`${inputClass} mt-1`}
        />
      </label>

      <label className="mt-4 block text-sm text-ink-60">
        Upload (optional — leave as &quot;Every upload&quot; to approve across all of them)
        <select
          value={uploadId}
          onChange={(e) => setUploadId(e.target.value)}
          className={`${inputClass} mt-1`}
        >
          <option value="">Every upload</option>
          {uploads.map((u) => (
            <option key={u.id} value={u.id}>
              {u.filename}
            </option>
          ))}
        </select>
      </label>

      <div className="mt-6 flex gap-3">
        <Button variant="secondary" onClick={handlePreview} loading={previewing}>
          Preview
        </Button>
        <Button onClick={handleApprove} loading={approving} disabled={!canApprove}>
          {preview ? `Approve ${preview.count} question(s)` : "Approve"}
        </Button>
      </div>

      {error && <p className="mt-4 text-sm text-signal">{error}</p>}

      {preview && !stale && (
        <div className="mt-6 rounded border border-ink-60/20 p-4 text-sm">
          <p>
            <span className="font-mono">{preview.count}</span> question(s) at or above {threshold} confidence
            will be approved.
          </p>
          {preview.skipped_no_correct_option > 0 && (
            <p className="mt-1 text-ink-60">
              {preview.skipped_no_correct_option} question(s) meet the threshold but have no correct option
              marked yet — those are skipped, not approved.
            </p>
          )}
          {preview.count === 0 && <p className="mt-1 text-ink-60">Nothing to approve at this threshold.</p>}
        </div>
      )}

      {stale && preview && (
        <p className="mt-4 text-sm text-ink-60">Inputs changed — preview again before approving.</p>
      )}

      {result && (
        <div className="mt-6 rounded border border-helix/40 bg-helix/10 p-4 text-sm">
          Approved {result.count} question(s).
        </div>
      )}
    </div>
  );
}
