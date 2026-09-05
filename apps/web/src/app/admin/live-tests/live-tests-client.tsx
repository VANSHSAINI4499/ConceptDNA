"use client";

import { useState } from "react";
import type { LiveAttemptItem } from "@conceptdna/shared-types";
import { ApiError, forceSubmitAttempt } from "@/lib/api";
import AdminDataTable, { type AdminDataTableColumn } from "@/components/admin/AdminDataTable";
import ConfirmDialog from "@/components/admin/ConfirmDialog";
import Badge from "@/components/Badge";
import { Toast } from "@/components/feedback/FeedbackComponents";
import { ZapIcon } from "@/components/Icons";

function formatRemaining(seconds: number | null): string {
  if (seconds === null) return "Untimed";
  if (seconds <= 0) return "Overdue";
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return `${m}m ${s}s`;
}

export default function LiveTestsClient({
  accessToken,
  initialAttempts,
}: {
  accessToken: string;
  initialAttempts: LiveAttemptItem[];
}) {
  const [attempts, setAttempts] = useState(initialAttempts);
  const [forcing, setForcing] = useState<LiveAttemptItem | null>(null);
  const [busy, setBusy] = useState(false);
  const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);

  async function confirmForceSubmit() {
    if (!forcing) return;
    setBusy(true);
    try {
      const result = await forceSubmitAttempt(accessToken, forcing.attempt_id);
      setAttempts((prev) => prev.filter((a) => a.attempt_id !== forcing.attempt_id));
      setToast({ message: `Submitted. Score: ${result.score ?? "—"}.`, type: "success" });
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    } finally {
      setBusy(false);
      setForcing(null);
    }
  }

  const columns: AdminDataTableColumn<LiveAttemptItem>[] = [
    { key: "student", header: "Student", render: (a) => <span className="font-medium text-ink">{a.student_name}</span> },
    { key: "test", header: "Test", render: (a) => a.template_name },
    { key: "started", header: "Started", render: (a) => new Date(a.started_at).toLocaleTimeString("en-US") },
    {
      key: "remaining",
      header: "Remaining",
      render: (a) => (
        <Badge tone={a.remaining_seconds !== null && a.remaining_seconds <= 0 ? "signal" : "neutral"}>
          {formatRemaining(a.remaining_seconds)}
        </Badge>
      ),
    },
  ];

  return (
    <div>
      <AdminDataTable
        columns={columns}
        rows={attempts}
        rowKey={(a) => a.attempt_id}
        emptyTitle="No live attempts"
        emptyDescription="No student is currently taking an admin-assigned test."
        emptyIcon={<ZapIcon size={24} />}
        rowActions={(a) => (
          <button className="text-xs text-signal hover:underline" onClick={() => setForcing(a)}>
            Force Submit
          </button>
        )}
      />

      <ConfirmDialog
        isOpen={forcing !== null}
        onClose={() => setForcing(null)}
        onConfirm={confirmForceSubmit}
        title="Force-submit this attempt?"
        description={`"${forcing?.student_name}" will be submitted immediately with whatever they've answered so far. This can't be undone.`}
        confirmLabel="Force Submit"
        danger
        loading={busy}
      />

      {toast && <Toast message={toast.message} type={toast.type} isOpen onClose={() => setToast(null)} />}
    </div>
  );
}
