"use client";

import { useMemo, useState } from "react";
import type { ChapterResponse, SubjectResponse } from "@conceptdna/shared-types";
import { ApiError, createChapter, deactivateChapter, updateChapter } from "@/lib/api";
import AdminDataTable, { type AdminDataTableColumn } from "@/components/admin/AdminDataTable";
import FilterBar, { filterFieldClass } from "@/components/admin/FilterBar";
import Button from "@/components/Button";
import Badge from "@/components/Badge";
import Dialog from "@/components/Dialog";
import ConfirmDialog from "@/components/admin/ConfirmDialog";
import Input from "@/components/Input";
import Select from "@/components/Select";
import { Toast } from "@/components/feedback/FeedbackComponents";
import { LayersIcon } from "@/components/Icons";

interface FormState {
  subject_id: string;
  name: string;
  order_index: string;
  weightage: string;
}

export default function ChaptersClient({
  accessToken,
  subjects,
  initialChapters,
}: {
  accessToken: string;
  subjects: SubjectResponse[];
  initialChapters: ChapterResponse[];
}) {
  const [chapters, setChapters] = useState(initialChapters);
  const [subjectFilter, setSubjectFilter] = useState<string>("all");
  const [dialogMode, setDialogMode] = useState<"create" | "edit" | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState<FormState>({
    subject_id: subjects[0]?.id ?? "",
    name: "",
    order_index: "0",
    weightage: "0",
  });
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [deactivating, setDeactivating] = useState<ChapterResponse | null>(null);
  const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);

  const subjectById = useMemo(() => new Map(subjects.map((s) => [s.id, s])), [subjects]);
  const visibleChapters = subjectFilter === "all" ? chapters : chapters.filter((c) => c.subject_id === subjectFilter);

  function openCreate() {
    setForm({ subject_id: subjectFilter !== "all" ? subjectFilter : subjects[0]?.id ?? "", name: "", order_index: "0", weightage: "0" });
    setFormError(null);
    setDialogMode("create");
  }

  function openEdit(chapter: ChapterResponse) {
    setEditingId(chapter.id);
    setForm({
      subject_id: chapter.subject_id,
      name: chapter.name,
      order_index: String(chapter.order_index),
      weightage: String(chapter.weightage),
    });
    setFormError(null);
    setDialogMode("edit");
  }

  async function handleSave() {
    setSaving(true);
    setFormError(null);
    try {
      if (dialogMode === "create") {
        const created = await createChapter(accessToken, {
          subject_id: form.subject_id,
          name: form.name,
          order_index: Number(form.order_index) || 0,
          weightage: Number(form.weightage) || 0,
        });
        setChapters((prev) => [...prev, created]);
        setToast({ message: "Chapter created.", type: "success" });
      } else if (dialogMode === "edit" && editingId) {
        const updated = await updateChapter(accessToken, editingId, {
          name: form.name,
          order_index: Number(form.order_index) || 0,
          weightage: Number(form.weightage) || 0,
        });
        setChapters((prev) => prev.map((c) => (c.id === updated.id ? updated : c)));
        setToast({ message: "Chapter updated.", type: "success" });
      }
      setDialogMode(null);
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Something went wrong.");
    } finally {
      setSaving(false);
    }
  }

  async function handleToggleActive(chapter: ChapterResponse) {
    if (chapter.is_active) {
      setDeactivating(chapter);
      return;
    }
    try {
      const updated = await updateChapter(accessToken, chapter.id, { is_active: true });
      setChapters((prev) => prev.map((c) => (c.id === updated.id ? updated : c)));
      setToast({ message: "Chapter reactivated.", type: "success" });
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    }
  }

  async function confirmDeactivate() {
    if (!deactivating) return;
    try {
      await deactivateChapter(accessToken, deactivating.id);
      setChapters((prev) => prev.map((c) => (c.id === deactivating.id ? { ...c, is_active: false } : c)));
      setToast({ message: "Chapter deactivated.", type: "success" });
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    } finally {
      setDeactivating(null);
    }
  }

  const columns: AdminDataTableColumn<ChapterResponse>[] = [
    { key: "name", header: "Name", render: (c) => <span className="font-medium text-ink">{c.name}</span> },
    {
      key: "subject",
      header: "Subject",
      render: (c) => subjectById.get(c.subject_id)?.name ?? "—",
    },
    { key: "order", header: "Order", render: (c) => <span className="font-mono text-ink-60">{c.order_index}</span> },
    {
      key: "weightage",
      header: "Weightage",
      render: (c) => <span className="font-mono text-ink-60">{c.weightage}%</span>,
    },
    {
      key: "status",
      header: "Status",
      render: (c) => <Badge tone={c.is_active ? "helix" : "neutral"}>{c.is_active ? "Active" : "Inactive"}</Badge>,
    },
  ];

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <FilterBar>
          <select className={filterFieldClass} value={subjectFilter} onChange={(e) => setSubjectFilter(e.target.value)}>
            <option value="all">All subjects</option>
            {subjects.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name} ({s.standard})
              </option>
            ))}
          </select>
        </FilterBar>
        <Button onClick={openCreate} disabled={subjects.length === 0}>
          New Chapter
        </Button>
      </div>

      {subjects.length === 0 && (
        <p className="mb-4 text-sm text-ink-60">Create a subject first — chapters live under one.</p>
      )}

      <AdminDataTable
        columns={columns}
        rows={visibleChapters}
        rowKey={(c) => c.id}
        emptyTitle="No chapters yet"
        emptyDescription="Create the first chapter under a subject."
        emptyIcon={<LayersIcon size={24} />}
        rowActions={(c) => (
          <div className="flex justify-end gap-3">
            <button className="text-xs text-helix hover:underline" onClick={() => openEdit(c)}>
              Edit
            </button>
            <button
              className={`text-xs hover:underline ${c.is_active ? "text-signal" : "text-helix"}`}
              onClick={() => handleToggleActive(c)}
            >
              {c.is_active ? "Deactivate" : "Reactivate"}
            </button>
          </div>
        )}
      />

      <Dialog
        isOpen={dialogMode !== null}
        onClose={() => setDialogMode(null)}
        title={dialogMode === "create" ? "New Chapter" : "Edit Chapter"}
        primaryAction={{ label: "Save", onClick: handleSave, loading: saving }}
        secondaryAction={{ label: "Cancel", onClick: () => setDialogMode(null), variant: "secondary" }}
      >
        <div className="space-y-4">
          {formError && <p className="text-sm text-signal">{formError}</p>}
          <Select
            label="Subject"
            options={subjects.map((s) => ({ value: s.id, label: `${s.name} (${s.standard})` }))}
            value={form.subject_id}
            disabled={dialogMode === "edit"}
            onChange={(e) => setForm({ ...form, subject_id: e.target.value })}
          />
          <Input label="Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <Input
            label="Order"
            type="number"
            value={form.order_index}
            onChange={(e) => setForm({ ...form, order_index: e.target.value })}
          />
          <Input
            label="Weightage (%)"
            type="number"
            value={form.weightage}
            onChange={(e) => setForm({ ...form, weightage: e.target.value })}
          />
        </div>
      </Dialog>

      <ConfirmDialog
        isOpen={deactivating !== null}
        onClose={() => setDeactivating(null)}
        onConfirm={confirmDeactivate}
        title="Deactivate this chapter?"
        description={`"${deactivating?.name}" will drop out of active dropdowns. You can reactivate it any time.`}
        confirmLabel="Deactivate"
        danger
      />

      {toast && <Toast message={toast.message} type={toast.type} isOpen onClose={() => setToast(null)} />}
    </div>
  );
}
