"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import type { StudentListItem } from "@conceptdna/shared-types";
import { ApiError, resetStudentPassword, updateStudent } from "@/lib/api";
import Dialog from "@/components/Dialog";
import { Toast } from "@/components/feedback/FeedbackComponents";

export default function StudentRowActions({
  accessToken,
  student,
}: {
  accessToken: string;
  student: StudentListItem;
}) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [resetLink, setResetLink] = useState<string | null>(null);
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

  return (
    <div className="flex justify-end gap-3">
      <button className="text-xs text-helix hover:underline disabled:opacity-50" disabled={busy} onClick={handleResetPassword}>
        Reset password
      </button>
      <button
        className={`text-xs hover:underline disabled:opacity-50 ${student.is_active ? "text-signal" : "text-helix"}`}
        disabled={busy}
        onClick={toggleActive}
      >
        {student.is_active ? "Deactivate" : "Reactivate"}
      </button>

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
