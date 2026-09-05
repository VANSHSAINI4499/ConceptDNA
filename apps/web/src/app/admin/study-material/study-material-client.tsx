"use client";

import { useMemo, useRef, useState } from "react";
import type { ChapterResponse, StudyMaterialResponse, SubjectResponse } from "@conceptdna/shared-types";
import { ApiError, createStudyMaterial, unpublishStudyMaterial, updateStudyMaterial } from "@/lib/api";
import AdminDataTable, { type AdminDataTableColumn } from "@/components/admin/AdminDataTable";
import Button from "@/components/Button";
import Badge from "@/components/Badge";
import Dialog from "@/components/Dialog";
import ConfirmDialog from "@/components/admin/ConfirmDialog";
import Input from "@/components/Input";
import Select from "@/components/Select";
import { Toast } from "@/components/feedback/FeedbackComponents";
import { BookOpenIcon } from "@/components/Icons";

const TYPE_OPTIONS = [
  { value: "pdf", label: "PDF" },
  { value: "video", label: "Video (link)" },
  { value: "note", label: "Note" },
];

interface FormState {
  subject_id: string;
  chapter_id: string;
  title: string;
  material_type: string;
  external_url: string;
}

export default function StudyMaterialClient({
  accessToken,
  subjects,
  chapters,
  initialMaterials,
}: {
  accessToken: string;
  subjects: SubjectResponse[];
  chapters: ChapterResponse[];
  initialMaterials: StudyMaterialResponse[];
}) {
  const [materials, setMaterials] = useState(initialMaterials);
  const [createOpen, setCreateOpen] = useState(false);
  const [form, setForm] = useState<FormState>({
    subject_id: subjects[0]?.id ?? "",
    chapter_id: "",
    title: "",
    material_type: "pdf",
    external_url: "",
  });
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [unpublishing, setUnpublishing] = useState<StudyMaterialResponse | null>(null);
  const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const subjectById = useMemo(() => new Map(subjects.map((s) => [s.id, s])), [subjects]);
  const chapterById = useMemo(() => new Map(chapters.map((c) => [c.id, c])), [chapters]);
  const chaptersForSubject = chapters.filter((c) => c.subject_id === form.subject_id);

  function openCreate() {
    setForm({ subject_id: subjects[0]?.id ?? "", chapter_id: "", title: "", material_type: "pdf", external_url: "" });
    setFormError(null);
    setCreateOpen(true);
  }

  async function handleCreate() {
    setSaving(true);
    setFormError(null);
    try {
      const file = form.material_type !== "video" ? fileInputRef.current?.files?.[0] : undefined;
      if (form.material_type !== "video" && !file) {
        setFormError("Choose a file to upload.");
        setSaving(false);
        return;
      }
      if (form.material_type === "video" && !form.external_url.trim()) {
        setFormError("A video needs a link.");
        setSaving(false);
        return;
      }
      const created = await createStudyMaterial(accessToken, {
        subject_id: form.subject_id,
        chapter_id: form.chapter_id || undefined,
        title: form.title,
        material_type: form.material_type,
        external_url: form.material_type === "video" ? form.external_url : undefined,
        file,
      });
      setMaterials((prev) => [created, ...prev]);
      setToast({ message: "Study material added.", type: "success" });
      setCreateOpen(false);
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Something went wrong.");
    } finally {
      setSaving(false);
    }
  }

  async function handleTogglePublish(material: StudyMaterialResponse) {
    if (material.is_published) {
      setUnpublishing(material);
      return;
    }
    try {
      const updated = await updateStudyMaterial(accessToken, material.id, { is_published: true });
      setMaterials((prev) => prev.map((m) => (m.id === updated.id ? updated : m)));
      setToast({ message: "Published.", type: "success" });
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    }
  }

  async function confirmUnpublish() {
    if (!unpublishing) return;
    try {
      await unpublishStudyMaterial(accessToken, unpublishing.id);
      setMaterials((prev) => prev.map((m) => (m.id === unpublishing.id ? { ...m, is_published: false } : m)));
      setToast({ message: "Unpublished.", type: "success" });
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    } finally {
      setUnpublishing(null);
    }
  }

  const columns: AdminDataTableColumn<StudyMaterialResponse>[] = [
    { key: "title", header: "Title", render: (m) => <span className="font-medium text-ink">{m.title}</span> },
    { key: "type", header: "Type", render: (m) => <Badge tone="neutral">{m.material_type}</Badge> },
    { key: "subject", header: "Subject", render: (m) => subjectById.get(m.subject_id)?.name ?? "—" },
    { key: "chapter", header: "Chapter", render: (m) => (m.chapter_id ? chapterById.get(m.chapter_id)?.name ?? "—" : "—") },
    {
      key: "status",
      header: "Status",
      render: (m) => <Badge tone={m.is_published ? "helix" : "neutral"}>{m.is_published ? "Published" : "Draft"}</Badge>,
    },
  ];

  return (
    <div>
      <div className="flex justify-end mb-4">
        <Button onClick={openCreate} disabled={subjects.length === 0}>
          Add Material
        </Button>
      </div>

      {subjects.length === 0 && (
        <p className="mb-4 text-sm text-ink-60">Create at least one subject before adding study material.</p>
      )}

      <AdminDataTable
        columns={columns}
        rows={materials}
        rowKey={(m) => m.id}
        emptyTitle="No study material yet"
        emptyDescription="Upload a PDF, note, or add a video link to get started."
        emptyIcon={<BookOpenIcon size={24} />}
        rowActions={(m) => (
          <button
            className={`text-xs hover:underline ${m.is_published ? "text-signal" : "text-helix"}`}
            onClick={() => handleTogglePublish(m)}
          >
            {m.is_published ? "Unpublish" : "Publish"}
          </button>
        )}
      />

      <Dialog
        isOpen={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Add Study Material"
        primaryAction={{ label: "Upload", onClick: handleCreate, loading: saving }}
        secondaryAction={{ label: "Cancel", onClick: () => setCreateOpen(false), variant: "secondary" }}
      >
        <div className="space-y-4">
          {formError && <p className="text-sm text-signal">{formError}</p>}
          <Input label="Title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          <Select
            label="Subject"
            options={subjects.map((s) => ({ value: s.id, label: `${s.name} (${s.standard})` }))}
            value={form.subject_id}
            onChange={(e) => setForm({ ...form, subject_id: e.target.value, chapter_id: "" })}
          />
          <Select
            label="Chapter (optional)"
            options={[{ value: "", label: "Subject-wide" }, ...chaptersForSubject.map((c) => ({ value: c.id, label: c.name }))]}
            value={form.chapter_id}
            onChange={(e) => setForm({ ...form, chapter_id: e.target.value })}
          />
          <Select
            label="Type"
            options={TYPE_OPTIONS}
            value={form.material_type}
            onChange={(e) => setForm({ ...form, material_type: e.target.value })}
          />
          {form.material_type === "video" ? (
            <Input
              label="Video URL"
              placeholder="https://…"
              value={form.external_url}
              onChange={(e) => setForm({ ...form, external_url: e.target.value })}
            />
          ) : (
            <label className="block">
              <span className="text-xs font-medium text-ink">File</span>
              <input ref={fileInputRef} type="file" className="mt-1.5 block w-full text-sm text-ink-60" />
            </label>
          )}
        </div>
      </Dialog>

      <ConfirmDialog
        isOpen={unpublishing !== null}
        onClose={() => setUnpublishing(null)}
        onConfirm={confirmUnpublish}
        title="Unpublish this material?"
        description={`"${unpublishing?.title}" will no longer be visible to students. The file/link stays intact and you can republish it any time.`}
        confirmLabel="Unpublish"
        danger
      />

      {toast && <Toast message={toast.message} type={toast.type} isOpen onClose={() => setToast(null)} />}
    </div>
  );
}
