"use client";

import { useState } from "react";
import Link from "next/link";
import type { BatchResponse, TestTemplateResponse } from "@conceptdna/shared-types";
import {
  ApiError,
  archiveTestTemplate,
  assignTestTemplate,
  duplicateTestTemplate,
  extendTemplateWindow,
} from "@/lib/api";
import AdminDataTable, { type AdminDataTableColumn } from "@/components/admin/AdminDataTable";
import Badge from "@/components/Badge";
import Dialog from "@/components/Dialog";
import Select from "@/components/Select";
import Input from "@/components/Input";
import { Toast } from "@/components/feedback/FeedbackComponents";
import { FileTextIcon } from "@/components/Icons";

const STATUS_TONE = { draft: "neutral", published: "helix", archived: "neutral" } as const;

export default function TestLibraryClient({
  accessToken,
  initialTemplates,
  batches,
}: {
  accessToken: string;
  initialTemplates: TestTemplateResponse[];
  batches: BatchResponse[];
}) {
  const [templates, setTemplates] = useState(initialTemplates);
  const [assigning, setAssigning] = useState<TestTemplateResponse | null>(null);
  const [assignBatch, setAssignBatch] = useState("");
  const [busy, setBusy] = useState(false);
  const [extending, setExtending] = useState<TestTemplateResponse | null>(null);
  const [extendUntil, setExtendUntil] = useState("");
  const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);

  async function handleArchive(t: TestTemplateResponse) {
    try {
      const updated = await archiveTestTemplate(accessToken, t.id);
      setTemplates((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
      setToast({ message: "Archived.", type: "success" });
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    }
  }

  async function handleDuplicate(t: TestTemplateResponse) {
    try {
      const copy = await duplicateTestTemplate(accessToken, t.id);
      setTemplates((prev) => [copy, ...prev]);
      setToast({ message: "Duplicated.", type: "success" });
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    }
  }

  async function handleAssign() {
    if (!assigning || !assignBatch) return;
    setBusy(true);
    try {
      const result = await assignTestTemplate(accessToken, assigning.id, { batch_id: assignBatch });
      const notes = [
        result.already_assigned_count ? `${result.already_assigned_count} already had it` : null,
        result.skipped_wrong_standard_count ? `${result.skipped_wrong_standard_count} skipped (wrong standard)` : null,
      ].filter(Boolean);
      setToast({
        message: `Assigned to ${result.assigned_count} student(s)${notes.length ? ` — ${notes.join(", ")}` : ""}.`,
        type: "success",
      });
      setAssigning(null);
      setAssignBatch("");
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    } finally {
      setBusy(false);
    }
  }

  async function handleExtend() {
    if (!extending || !extendUntil) return;
    setBusy(true);
    try {
      const updated = await extendTemplateWindow(accessToken, extending.id, new Date(extendUntil).toISOString());
      setTemplates((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
      setToast({ message: "Window extended.", type: "success" });
      setExtending(null);
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    } finally {
      setBusy(false);
    }
  }

  const columns: AdminDataTableColumn<TestTemplateResponse>[] = [
    {
      key: "name",
      header: "Name",
      render: (t) => (
        <Link href={`/admin/analytics?template_id=${t.id}`} className="font-medium text-ink hover:text-helix transition-colors">
          {t.name}
        </Link>
      ),
    },
    { key: "type", header: "Type", render: (t) => t.test_type },
    { key: "standard", header: "Standard", render: (t) => t.standard },
    { key: "questions", header: "Questions", render: (t) => <span className="font-mono text-ink-60">{t.question_count}</span> },
    { key: "status", header: "Status", render: (t) => <Badge tone={STATUS_TONE[t.status]}>{t.status}</Badge> },
    {
      key: "until",
      header: "Available Until",
      render: (t) => (t.available_until ? new Date(t.available_until).toLocaleString("en-US") : "—"),
    },
  ];

  return (
    <div>
      <AdminDataTable
        columns={columns}
        rows={templates}
        rowKey={(t) => t.id}
        emptyTitle="No tests yet"
        emptyDescription="Create a test to get started."
        emptyIcon={<FileTextIcon size={24} />}
        rowActions={(t) => (
          <div className="flex justify-end gap-3">
            {t.status === "draft" && (
              <Link href={`/admin/create-test?template_id=${t.id}`} className="text-xs text-helix hover:underline">
                Edit
              </Link>
            )}
            {t.status === "published" && (
              <>
                <button className="text-xs text-helix hover:underline" onClick={() => setAssigning(t)}>
                  Assign
                </button>
                <button className="text-xs text-helix hover:underline" onClick={() => setExtending(t)}>
                  Extend
                </button>
              </>
            )}
            <button className="text-xs text-helix hover:underline" onClick={() => handleDuplicate(t)}>
              Duplicate
            </button>
            {t.status !== "archived" && (
              <button className="text-xs text-signal hover:underline" onClick={() => handleArchive(t)}>
                Archive
              </button>
            )}
          </div>
        )}
      />

      <Dialog
        isOpen={assigning !== null}
        onClose={() => setAssigning(null)}
        title="Assign to Batch"
        primaryAction={{ label: "Assign", onClick: handleAssign, loading: busy }}
        secondaryAction={{ label: "Cancel", onClick: () => setAssigning(null), variant: "secondary" }}
      >
        <Select
          label="Batch"
          options={[{ value: "", label: "Choose a batch…" }, ...batches.map((b) => ({ value: b.id, label: b.name }))]}
          value={assignBatch}
          onChange={(e) => setAssignBatch(e.target.value)}
        />
      </Dialog>

      <Dialog
        isOpen={extending !== null}
        onClose={() => setExtending(null)}
        title="Extend Availability Window"
        primaryAction={{ label: "Extend", onClick: handleExtend, loading: busy }}
        secondaryAction={{ label: "Cancel", onClick: () => setExtending(null), variant: "secondary" }}
      >
        <Input
          label="Available until"
          type="datetime-local"
          value={extendUntil}
          onChange={(e) => setExtendUntil(e.target.value)}
        />
      </Dialog>

      {toast && <Toast message={toast.message} type={toast.type} isOpen onClose={() => setToast(null)} />}
    </div>
  );
}
