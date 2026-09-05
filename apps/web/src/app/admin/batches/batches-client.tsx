"use client";

import { useState } from "react";
import Link from "next/link";
import type { BatchResponse } from "@conceptdna/shared-types";
import { ApiError, createBatch, deactivateBatch, updateBatch } from "@/lib/api";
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
  { value: "", label: "Any standard" },
  { value: "11th", label: "11th" },
  { value: "12th", label: "12th" },
  { value: "dropper", label: "Dropper" },
];

interface FormState {
  name: string;
  standard: string;
  code: string;
  description: string;
}

const EMPTY_FORM: FormState = { name: "", standard: "", code: "", description: "" };

export default function BatchesClient({
  accessToken,
  initialBatches,
}: {
  accessToken: string;
  initialBatches: BatchResponse[];
}) {
  const [batches, setBatches] = useState(initialBatches);
  const [dialogMode, setDialogMode] = useState<"create" | "edit" | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [deactivating, setDeactivating] = useState<BatchResponse | null>(null);
  const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);

  function openCreate() {
    setForm(EMPTY_FORM);
    setFormError(null);
    setDialogMode("create");
  }

  function openEdit(batch: BatchResponse) {
    setEditingId(batch.id);
    setForm({ name: batch.name, standard: batch.standard ?? "", code: batch.code ?? "", description: batch.description ?? "" });
    setFormError(null);
    setDialogMode("edit");
  }

  async function handleSave() {
    setSaving(true);
    setFormError(null);
    try {
      const body = {
        name: form.name,
        standard: (form.standard || null) as "11th" | "12th" | "dropper" | null,
        code: form.code || null,
        description: form.description || null,
      };
      if (dialogMode === "create") {
        const created = await createBatch(accessToken, body);
        setBatches((prev) => [created, ...prev]);
        setToast({ message: "Batch created.", type: "success" });
      } else if (dialogMode === "edit" && editingId) {
        const updated = await updateBatch(accessToken, editingId, body);
        setBatches((prev) => prev.map((b) => (b.id === updated.id ? updated : b)));
        setToast({ message: "Batch updated.", type: "success" });
      }
      setDialogMode(null);
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Something went wrong.");
    } finally {
      setSaving(false);
    }
  }

  async function handleToggleActive(batch: BatchResponse) {
    if (batch.is_active) {
      setDeactivating(batch);
      return;
    }
    try {
      const updated = await updateBatch(accessToken, batch.id, { is_active: true });
      setBatches((prev) => prev.map((b) => (b.id === updated.id ? updated : b)));
      setToast({ message: "Batch reactivated.", type: "success" });
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    }
  }

  async function confirmDeactivate() {
    if (!deactivating) return;
    try {
      await deactivateBatch(accessToken, deactivating.id);
      setBatches((prev) => prev.map((b) => (b.id === deactivating.id ? { ...b, is_active: false } : b)));
      setToast({ message: "Batch deactivated.", type: "success" });
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    } finally {
      setDeactivating(null);
    }
  }

  const columns: AdminDataTableColumn<BatchResponse>[] = [
    {
      key: "name",
      header: "Name",
      render: (b) => (
        <Link href={`/admin/students?batch_id=${b.id}`} className="font-medium text-ink hover:text-helix transition-colors">
          {b.name}
        </Link>
      ),
    },
    { key: "standard", header: "Standard", render: (b) => b.standard ?? "—" },
    { key: "code", header: "Code", render: (b) => <span className="font-mono text-ink-60">{b.code ?? "—"}</span> },
    { key: "count", header: "Students", render: (b) => <span className="font-mono text-ink-60">{b.student_count}</span> },
    {
      key: "status",
      header: "Status",
      render: (b) => <Badge tone={b.is_active ? "helix" : "neutral"}>{b.is_active ? "Active" : "Inactive"}</Badge>,
    },
  ];

  return (
    <div>
      <div className="flex justify-end mb-4">
        <Button onClick={openCreate}>New Batch</Button>
      </div>

      <AdminDataTable
        columns={columns}
        rows={batches}
        rowKey={(b) => b.id}
        emptyTitle="No batches yet"
        emptyDescription="Create the first batch to start grouping students."
        emptyIcon={<LayersIcon size={24} />}
        rowActions={(b) => (
          <div className="flex justify-end gap-3">
            <Link href={`/admin/students?batch_id=${b.id}`} className="text-xs text-helix hover:underline">
              Roster
            </Link>
            <button className="text-xs text-helix hover:underline" onClick={() => openEdit(b)}>
              Edit
            </button>
            <button
              className={`text-xs hover:underline ${b.is_active ? "text-signal" : "text-helix"}`}
              onClick={() => handleToggleActive(b)}
            >
              {b.is_active ? "Deactivate" : "Reactivate"}
            </button>
          </div>
        )}
      />

      <Dialog
        isOpen={dialogMode !== null}
        onClose={() => setDialogMode(null)}
        title={dialogMode === "create" ? "New Batch" : "Edit Batch"}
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
            onChange={(e) => setForm({ ...form, standard: e.target.value })}
          />
          <Input label="Code" value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} />
          <Input
            label="Description"
            value={form.description}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
          />
        </div>
      </Dialog>

      <ConfirmDialog
        isOpen={deactivating !== null}
        onClose={() => setDeactivating(null)}
        onConfirm={confirmDeactivate}
        title="Deactivate this batch?"
        description={`"${deactivating?.name}" will drop out of active dropdowns. Its students keep their assignment and you can reactivate it any time.`}
        confirmLabel="Deactivate"
        danger
      />

      {toast && <Toast message={toast.message} type={toast.type} isOpen onClose={() => setToast(null)} />}
    </div>
  );
}
