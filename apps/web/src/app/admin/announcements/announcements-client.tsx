"use client";

import { useState } from "react";
import type { AnnouncementResponse, BatchResponse, PlanResponse } from "@conceptdna/shared-types";
import { ApiError, archiveAnnouncement, createAnnouncement } from "@/lib/api";
import AdminDataTable, { type AdminDataTableColumn } from "@/components/admin/AdminDataTable";
import Badge from "@/components/Badge";
import Button from "@/components/Button";
import Dialog from "@/components/Dialog";
import Input from "@/components/Input";
import Select from "@/components/Select";
import { Textarea } from "@/components/forms/FormControls";
import ConfirmDialog from "@/components/admin/ConfirmDialog";
import { Toast } from "@/components/feedback/FeedbackComponents";
import { MegaphoneIcon } from "@/components/Icons";

const STATUS_TONE = { draft: "neutral", scheduled: "signal", published: "helix", archived: "neutral" } as const;

type TargetType = "all" | "batch" | "plan";

const EMPTY_FORM = { title: "", body: "", target_type: "all" as TargetType, target_id: "", starts_at: "", ends_at: "" };

export default function AnnouncementsClient({
  accessToken,
  initialAnnouncements,
  batches,
  plans,
}: {
  accessToken: string;
  initialAnnouncements: AnnouncementResponse[];
  batches: BatchResponse[];
  plans: PlanResponse[];
}) {
  const [announcements, setAnnouncements] = useState(initialAnnouncements);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [archiving, setArchiving] = useState<AnnouncementResponse | null>(null);
  const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);

  function openCreate() {
    const now = new Date();
    now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
    setForm({ ...EMPTY_FORM, starts_at: now.toISOString().slice(0, 16) });
    setFormError(null);
    setDialogOpen(true);
  }

  async function handleSave() {
    setSaving(true);
    setFormError(null);
    try {
      if (!form.title.trim() || !form.body.trim()) throw new ApiError("Title and body are required.");
      const created = await createAnnouncement(accessToken, {
        title: form.title,
        body: form.body,
        target_type: form.target_type,
        target_batch_id: form.target_type === "batch" ? form.target_id : null,
        target_plan_id: form.target_type === "plan" ? form.target_id : null,
        starts_at: new Date(form.starts_at).toISOString(),
        ends_at: form.ends_at ? new Date(form.ends_at).toISOString() : null,
      });
      setAnnouncements((prev) => [created, ...prev]);
      setToast({ message: `Announcement ${created.status}.`, type: "success" });
      setDialogOpen(false);
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Something went wrong.");
    } finally {
      setSaving(false);
    }
  }

  async function confirmArchive() {
    if (!archiving) return;
    try {
      const updated = await archiveAnnouncement(accessToken, archiving.id);
      setAnnouncements((prev) => prev.map((a) => (a.id === updated.id ? updated : a)));
      setToast({ message: "Announcement archived.", type: "success" });
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    } finally {
      setArchiving(null);
    }
  }

  const targetOptions =
    form.target_type === "batch"
      ? batches.map((b) => ({ value: b.id, label: b.name }))
      : form.target_type === "plan"
        ? plans.map((p) => ({ value: p.code, label: p.name }))
        : [];

  const columns: AdminDataTableColumn<AnnouncementResponse>[] = [
    { key: "title", header: "Title", render: (a) => a.title },
    { key: "target", header: "Target", render: (a) => a.target_type },
    { key: "status", header: "Status", render: (a) => <Badge tone={STATUS_TONE[a.status]}>{a.status}</Badge> },
    { key: "starts", header: "Starts", render: (a) => new Date(a.starts_at).toLocaleString("en-US") },
    { key: "ends", header: "Ends", render: (a) => (a.ends_at ? new Date(a.ends_at).toLocaleString("en-US") : "No end") },
  ];

  return (
    <div>
      <div className="mb-4 flex justify-end">
        <Button onClick={openCreate}>New Announcement</Button>
      </div>

      <AdminDataTable
        columns={columns}
        rows={announcements}
        rowKey={(a) => a.id}
        emptyTitle="No announcements yet"
        emptyIcon={<MegaphoneIcon size={24} />}
        rowActions={(a) =>
          a.status !== "archived" ? (
            <button className="text-xs text-signal hover:underline" onClick={() => setArchiving(a)}>
              Archive
            </button>
          ) : null
        }
      />

      <Dialog
        isOpen={dialogOpen}
        onClose={() => setDialogOpen(false)}
        title="New Announcement"
        primaryAction={{ label: "Create", onClick: handleSave, loading: saving }}
        secondaryAction={{ label: "Cancel", onClick: () => setDialogOpen(false), variant: "secondary" }}
      >
        <div className="space-y-4">
          {formError && <p className="text-sm text-signal">{formError}</p>}
          <Input label="Title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          <Textarea label="Body" value={form.body} onChange={(e) => setForm({ ...form, body: e.target.value })} />
          <Select
            label="Target"
            options={[
              { value: "all", label: "All students" },
              { value: "batch", label: "A batch" },
              { value: "plan", label: "A plan" },
            ]}
            value={form.target_type}
            onChange={(e) => setForm({ ...form, target_type: e.target.value as TargetType, target_id: "" })}
          />
          {form.target_type !== "all" && (
            <Select
              label={form.target_type === "batch" ? "Batch" : "Plan"}
              options={targetOptions}
              value={form.target_id}
              onChange={(e) => setForm({ ...form, target_id: e.target.value })}
            />
          )}
          <div className="grid grid-cols-2 gap-3">
            <Input
              label="Starts"
              type="datetime-local"
              value={form.starts_at}
              onChange={(e) => setForm({ ...form, starts_at: e.target.value })}
            />
            <Input
              label="Ends (optional)"
              type="datetime-local"
              value={form.ends_at}
              onChange={(e) => setForm({ ...form, ends_at: e.target.value })}
            />
          </div>
        </div>
      </Dialog>

      <ConfirmDialog
        isOpen={archiving !== null}
        onClose={() => setArchiving(null)}
        onConfirm={confirmArchive}
        title="Archive this announcement?"
        description={`"${archiving?.title}" will stop showing on student dashboards immediately.`}
        confirmLabel="Archive"
        danger
      />

      {toast && <Toast message={toast.message} type={toast.type} isOpen onClose={() => setToast(null)} />}
    </div>
  );
}
