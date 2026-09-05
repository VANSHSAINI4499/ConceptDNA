"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import type { BatchResponse, StudentDetailResponse } from "@conceptdna/shared-types";
import { ApiError, resetStudentPassword, updateStudent } from "@/lib/api";
import Button from "@/components/Button";
import Dialog from "@/components/Dialog";
import Select from "@/components/Select";
import { Toast } from "@/components/feedback/FeedbackComponents";

export default function StudentDetailActions({
  accessToken,
  student,
  batches,
}: {
  accessToken: string;
  student: StudentDetailResponse;
  batches: BatchResponse[];
}) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [resetLink, setResetLink] = useState<string | null>(null);
  const [batchDialogOpen, setBatchDialogOpen] = useState(false);
  const [selectedBatch, setSelectedBatch] = useState(student.batch_id ?? "");
  const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);

  async function toggleActive() {
    setBusy(true);
    try {
      await updateStudent(accessToken, student.id, { is_active: !student.is_active });
      router.refresh();
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    } finally {
      setBusy(false);
    }
  }

  async function handleResetPassword() {
    setBusy(true);
    try {
      const { reset_link } = await resetStudentPassword(accessToken, student.id);
      setResetLink(reset_link);
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    } finally {
      setBusy(false);
    }
  }

  async function handleSaveBatch() {
    setBusy(true);
    try {
      if (selectedBatch) {
        await updateStudent(accessToken, student.id, { batch_id: selectedBatch });
      } else {
        await updateStudent(accessToken, student.id, { clear_batch: true });
      }
      setBatchDialogOpen(false);
      router.refresh();
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex shrink-0 items-center gap-2">
      <Button variant="secondary" size="sm" onClick={() => setBatchDialogOpen(true)}>
        Assign Batch
      </Button>
      <Button variant="secondary" size="sm" disabled={busy} onClick={handleResetPassword}>
        Reset Password
      </Button>
      <Button variant={student.is_active ? "danger" : "primary"} size="sm" disabled={busy} onClick={toggleActive}>
        {student.is_active ? "Deactivate" : "Reactivate"}
      </Button>

      <Dialog
        isOpen={batchDialogOpen}
        onClose={() => setBatchDialogOpen(false)}
        title="Assign to Batch"
        primaryAction={{ label: "Save", onClick: handleSaveBatch, loading: busy }}
        secondaryAction={{ label: "Cancel", onClick: () => setBatchDialogOpen(false), variant: "secondary" }}
      >
        <Select
          label="Batch"
          options={[{ value: "", label: "Unassigned" }, ...batches.map((b) => ({ value: b.id, label: b.name }))]}
          value={selectedBatch}
          onChange={(e) => setSelectedBatch(e.target.value)}
        />
      </Dialog>

      <Dialog isOpen={resetLink !== null} onClose={() => setResetLink(null)} title="Password reset link" size="lg">
        <p className="text-sm text-ink-60">
          No email provider is wired up yet — copy this link and relay it to the student yourself.
        </p>
        <p className="mt-3 break-all rounded bg-paper-muted p-3 font-mono text-xs text-ink">{resetLink}</p>
      </Dialog>

      {toast && <Toast message={toast.message} type={toast.type} isOpen onClose={() => setToast(null)} />}
    </div>
  );
}
