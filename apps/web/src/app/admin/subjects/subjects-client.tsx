"use client";

import { useState } from "react";
import type { SubjectResponse } from "@conceptdna/shared-types";
import { ApiError, createSubject, deactivateSubject, updateSubject } from "@/lib/api";
import AdminDataTable, { type AdminDataTableColumn } from "@/components/admin/AdminDataTable";
import Button from "@/components/Button";
import Badge from "@/components/Badge";
import Dialog from "@/components/Dialog";
import ConfirmDialog from "@/components/admin/ConfirmDialog";
import Input from "@/components/Input";
import Select from "@/components/Select";
import { Toast } from "@/components/feedback/FeedbackComponents";
import { LayersIcon } from "@/components/Icons";

const STANDARD_OPTIONS = [
  { value: "11th", label: "11th" },
  { value: "12th", label: "12th" },
  { value: "dropper", label: "Dropper" },
];

interface FormState {
  name: string;
  standard: string;
  code: string;
  order_index: string;
}

const EMPTY_FORM: FormState = { name: "", standard: "11th", code: "", order_index: "0" };

export default function SubjectsClient({
  accessToken,
  initialSubjects,
}: {
  accessToken: string;
  initialSubjects: SubjectResponse[];
}) {
  const [subjects, setSubjects] = useState(initialSubjects);
  const [dialogMode, setDialogMode] = useState<"create" | "edit" | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [deactivating, setDeactivating] = useState<SubjectResponse | null>(null);
  const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);

  function openCreate() {
    setForm(EMPTY_FORM);
    setFormError(null);
    setDialogMode("create");
  }

  function openEdit(subject: SubjectResponse) {
    setEditingId(subject.id);
    setForm({
      name: subject.name,
      standard: subject.standard,
      code: subject.code,
      order_index: String(subject.order_index),
    });
    setFormError(null);
    setDialogMode("edit");
  }

  async function handleSave() {
    setSaving(true);
    setFormError(null);
    try {
      if (dialogMode === "create") {
        const created = await createSubject(accessToken, {
          name: form.name,
          standard: form.standard as "11th" | "12th" | "dropper",
          code: form.code,
          order_index: Number(form.order_index) || 0,
        });
        setSubjects((prev) => [...prev, created].sort((a, b) => a.order_index - b.order_index));
        setToast({ message: "Subject created.", type: "success" });
      } else if (dialogMode === "edit" && editingId) {
        const updated = await updateSubject(accessToken, editingId, {
          name: form.name,
          code: form.code,
          order_index: Number(form.order_index) || 0,
        });
        setSubjects((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
        setToast({ message: "Subject updated.", type: "success" });
      }
      setDialogMode(null);
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Something went wrong.");
    } finally {
      setSaving(false);
    }
  }

  async function handleToggleActive(subject: SubjectResponse) {
    if (subject.is_active) {
      setDeactivating(subject);
      return;
    }
    try {
      const updated = await updateSubject(accessToken, subject.id, { is_active: true });
      setSubjects((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
      setToast({ message: "Subject reactivated.", type: "success" });
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    }
  }

  async function confirmDeactivate() {
    if (!deactivating) return;
    try {
      await deactivateSubject(accessToken, deactivating.id);
      setSubjects((prev) => prev.map((s) => (s.id === deactivating.id ? { ...s, is_active: false } : s)));
      setToast({ message: "Subject deactivated.", type: "success" });
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    } finally {
      setDeactivating(null);
    }
  }

  const columns: AdminDataTableColumn<SubjectResponse>[] = [
    { key: "name", header: "Name", render: (s) => <span className="font-medium text-ink">{s.name}</span> },
    { key: "standard", header: "Standard", render: (s) => s.standard },
    { key: "code", header: "Code", render: (s) => <span className="font-mono text-ink-60">{s.code}</span> },
    { key: "order", header: "Order", render: (s) => <span className="font-mono text-ink-60">{s.order_index}</span> },
    {
      key: "status",
      header: "Status",
      render: (s) => <Badge tone={s.is_active ? "helix" : "neutral"}>{s.is_active ? "Active" : "Inactive"}</Badge>,
    },
  ];

  return (
    <div>
      <div className="flex justify-end mb-4">
        <Button onClick={openCreate}>New Subject</Button>
      </div>

      <AdminDataTable
        columns={columns}
        rows={subjects}
        rowKey={(s) => s.id}
        emptyTitle="No subjects yet"
        emptyDescription="Create the first subject to start building the curriculum taxonomy."
        emptyIcon={<LayersIcon size={24} />}
        rowActions={(s) => (
          <div className="flex justify-end gap-3">
            <button className="text-xs text-helix hover:underline" onClick={() => openEdit(s)}>
              Edit
            </button>
            <button
              className={`text-xs hover:underline ${s.is_active ? "text-signal" : "text-helix"}`}
              onClick={() => handleToggleActive(s)}
            >
              {s.is_active ? "Deactivate" : "Reactivate"}
            </button>
          </div>
        )}
      />

      <Dialog
        isOpen={dialogMode !== null}
        onClose={() => setDialogMode(null)}
        title={dialogMode === "create" ? "New Subject" : "Edit Subject"}
        primaryAction={{ label: "Save", onClick: handleSave, loading: saving }}
        secondaryAction={{ label: "Cancel", onClick: () => setDialogMode(null), variant: "secondary" }}
      >
        <div className="space-y-4">
          {formError && <p className="text-sm text-signal">{formError}</p>}
          <Input label="Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <Select
            label="Standard"
            options={STANDARD_OPTIONS}
            value={form.standard}
            disabled={dialogMode === "edit"}
            onChange={(e) => setForm({ ...form, standard: e.target.value })}
          />
          <Input label="Code" value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} />
          <Input
            label="Order"
            type="number"
            value={form.order_index}
            onChange={(e) => setForm({ ...form, order_index: e.target.value })}
          />
        </div>
      </Dialog>

      <ConfirmDialog
        isOpen={deactivating !== null}
        onClose={() => setDeactivating(null)}
        onConfirm={confirmDeactivate}
        title="Deactivate this subject?"
        description={`"${deactivating?.name}" will drop out of active dropdowns. Its chapters and study material are untouched, and you can reactivate it any time.`}
        confirmLabel="Deactivate"
        danger
      />

      {toast && <Toast message={toast.message} type={toast.type} isOpen onClose={() => setToast(null)} />}
    </div>
  );
}
