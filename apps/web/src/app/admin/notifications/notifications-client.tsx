"use client";

import { useState } from "react";
import type {
  BatchResponse,
  NotificationDetail,
  NotificationListItem,
  NotificationTemplateResponse,
  StudentListItem,
} from "@conceptdna/shared-types";
import {
  ApiError,
  createNotificationTemplate,
  getNotification,
  listStudents,
  sendNotification,
} from "@/lib/api";
import AdminDataTable, { type AdminDataTableColumn } from "@/components/admin/AdminDataTable";
import Badge from "@/components/Badge";
import Button from "@/components/Button";
import Dialog from "@/components/Dialog";
import Input from "@/components/Input";
import Select from "@/components/Select";
import { Textarea } from "@/components/forms/FormControls";
import { Toast } from "@/components/feedback/FeedbackComponents";
import { BellIcon, SearchIcon } from "@/components/Icons";

type Audience = "student" | "batch" | "all";

export default function NotificationsClient({
  accessToken,
  initialTemplates,
  initialLog,
  batches,
}: {
  accessToken: string;
  initialTemplates: NotificationTemplateResponse[];
  initialLog: NotificationListItem[];
  batches: BatchResponse[];
}) {
  const [templates, setTemplates] = useState(initialTemplates);
  const [log, setLog] = useState(initialLog);
  const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);

  const [audience, setAudience] = useState<Audience>("all");
  const [batchId, setBatchId] = useState(batches[0]?.id ?? "");
  const [studentQuery, setStudentQuery] = useState("");
  const [studentResults, setStudentResults] = useState<StudentListItem[] | null>(null);
  const [selectedStudent, setSelectedStudent] = useState<StudentListItem | null>(null);
  const [templateId, setTemplateId] = useState("");
  const [subject, setSubject] = useState("");
  const [bodyHtml, setBodyHtml] = useState("");
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);

  const [templateDialogOpen, setTemplateDialogOpen] = useState(false);
  const [newTemplate, setNewTemplate] = useState({ name: "", subject: "", body_html: "" });
  const [savingTemplate, setSavingTemplate] = useState(false);

  const [detail, setDetail] = useState<NotificationDetail | null>(null);

  async function handleStudentSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!studentQuery.trim()) return;
    try {
      const res = await listStudents(accessToken, { search: studentQuery.trim(), page_size: 10 });
      setStudentResults(res.items);
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Could not search students.", type: "error" });
    }
  }

  async function handleSend() {
    setSending(true);
    setSendError(null);
    try {
      if (audience === "student" && !selectedStudent) throw new ApiError("Pick a student first.");
      const created = await sendNotification(accessToken, {
        target_type: audience,
        target_id: audience === "student" ? selectedStudent!.id : audience === "batch" ? batchId : null,
        template_id: templateId || null,
        subject: templateId ? null : subject,
        body_html: templateId ? null : bodyHtml,
      });
      setLog((prev) => [created, ...prev]);
      setToast({
        message: `Sent to ${created.recipient_count} recipient(s) — ${created.sent_count} sent, ${created.failed_count} failed.`,
        type: created.failed_count > 0 ? "error" : "success",
      });
      setSubject("");
      setBodyHtml("");
      setTemplateId("");
      setSelectedStudent(null);
      setStudentResults(null);
      setStudentQuery("");
    } catch (err) {
      setSendError(err instanceof ApiError ? err.message : "Something went wrong.");
    } finally {
      setSending(false);
    }
  }

  async function handleCreateTemplate() {
    setSavingTemplate(true);
    try {
      const created = await createNotificationTemplate(accessToken, newTemplate);
      setTemplates((prev) => [created, ...prev]);
      setTemplateDialogOpen(false);
      setNewTemplate({ name: "", subject: "", body_html: "" });
      setToast({ message: "Template created.", type: "success" });
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    } finally {
      setSavingTemplate(false);
    }
  }

  async function openDetail(id: string) {
    try {
      const full = await getNotification(accessToken, id);
      setDetail(full);
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Could not load notification.", type: "error" });
    }
  }

  const logColumns: AdminDataTableColumn<NotificationListItem>[] = [
    {
      key: "subject",
      header: "Subject",
      render: (n) => (
        <button className="text-left hover:text-helix" onClick={() => openDetail(n.id)}>
          {n.subject}
        </button>
      ),
    },
    { key: "target", header: "Target", render: (n) => n.target_label },
    {
      key: "delivery",
      header: "Delivery",
      render: (n) => (
        <div className="flex gap-2">
          <Badge tone="helix">{n.sent_count} sent</Badge>
          {n.failed_count > 0 && <Badge tone="signal">{n.failed_count} failed</Badge>}
          {n.read_count > 0 && <Badge tone="neutral">{n.read_count} read</Badge>}
        </div>
      ),
    },
    { key: "by", header: "Sent by", render: (n) => n.sent_by_name },
    { key: "created", header: "Date", render: (n) => new Date(n.created_at).toLocaleString("en-US") },
  ];

  return (
    <div className="space-y-10">
      <section>
        <h3 className="mb-3 font-serif text-lg text-ink">Send a notification</h3>
        {sendError && <p className="mb-3 text-sm text-signal">{sendError}</p>}
        <div className="space-y-4">
          <Select
            label="Audience"
            options={[
              { value: "all", label: "All students" },
              { value: "batch", label: "A batch" },
              { value: "student", label: "One student" },
            ]}
            value={audience}
            onChange={(e) => setAudience(e.target.value as Audience)}
          />

          {audience === "batch" && (
            <Select
              label="Batch"
              options={batches.map((b) => ({ value: b.id, label: b.name }))}
              value={batchId}
              onChange={(e) => setBatchId(e.target.value)}
            />
          )}

          {audience === "student" && (
            <div>
              <form onSubmit={handleStudentSearch} className="flex gap-3">
                <Input
                  value={studentQuery}
                  onChange={(e) => setStudentQuery(e.target.value)}
                  placeholder="Search by name or email…"
                  leftIcon={<SearchIcon size={16} />}
                />
                <Button type="submit" variant="secondary">
                  Search
                </Button>
              </form>
              {selectedStudent ? (
                <p className="mt-2 text-sm text-ink">
                  Sending to <strong>{selectedStudent.full_name}</strong>{" "}
                  <button className="text-xs text-helix hover:underline" onClick={() => setSelectedStudent(null)}>
                    (change)
                  </button>
                </p>
              ) : (
                studentResults && (
                  <div className="mt-2 space-y-1">
                    {studentResults.map((s) => (
                      <button
                        key={s.id}
                        onClick={() => setSelectedStudent(s)}
                        className="block w-full rounded-md border border-ink-60/15 px-3 py-2 text-left text-sm hover:border-helix"
                      >
                        {s.full_name} — <span className="text-ink-60">{s.email}</span>
                      </button>
                    ))}
                  </div>
                )
              )}
            </div>
          )}

          <Select
            label="Template (optional)"
            options={[
              { value: "", label: "Ad-hoc message" },
              ...templates.map((t) => ({ value: t.id, label: t.name })),
            ]}
            value={templateId}
            onChange={(e) => setTemplateId(e.target.value)}
          />

          {!templateId && (
            <>
              <Input label="Subject" value={subject} onChange={(e) => setSubject(e.target.value)} />
              <Textarea
                label="Message (HTML)"
                value={bodyHtml}
                onChange={(e) => setBodyHtml(e.target.value)}
                placeholder="<p>Your message…</p>"
              />
            </>
          )}

          <div className="flex justify-end gap-3">
            <Button variant="secondary" onClick={() => setTemplateDialogOpen(true)}>
              New template
            </Button>
            <Button onClick={handleSend} loading={sending}>
              Send
            </Button>
          </div>
        </div>
      </section>

      <section>
        <h3 className="mb-3 font-serif text-lg text-ink">Delivery log</h3>
        <AdminDataTable
          columns={logColumns}
          rows={log}
          rowKey={(n) => n.id}
          emptyTitle="No notifications sent yet"
          emptyIcon={<BellIcon size={24} />}
        />
      </section>

      <Dialog
        isOpen={templateDialogOpen}
        onClose={() => setTemplateDialogOpen(false)}
        title="New Template"
        primaryAction={{ label: "Create", onClick: handleCreateTemplate, loading: savingTemplate }}
        secondaryAction={{ label: "Cancel", onClick: () => setTemplateDialogOpen(false), variant: "secondary" }}
      >
        <div className="space-y-4">
          <Input label="Name" value={newTemplate.name} onChange={(e) => setNewTemplate({ ...newTemplate, name: e.target.value })} />
          <Input
            label="Subject"
            value={newTemplate.subject}
            onChange={(e) => setNewTemplate({ ...newTemplate, subject: e.target.value })}
          />
          <Textarea
            label="Body (HTML)"
            value={newTemplate.body_html}
            onChange={(e) => setNewTemplate({ ...newTemplate, body_html: e.target.value })}
          />
        </div>
      </Dialog>

      <Dialog isOpen={detail !== null} onClose={() => setDetail(null)} title={detail?.subject} size="lg">
        {detail && (
          <div className="space-y-4 text-sm">
            <p className="text-ink-60">Target: {detail.target_label}</p>
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-ink-60/20 text-ink-60">
                  <th className="py-2 font-normal">Student</th>
                  <th className="py-2 font-normal">Status</th>
                  <th className="py-2 font-normal">Detail</th>
                </tr>
              </thead>
              <tbody>
                {detail.deliveries.map((d) => (
                  <tr key={d.id} className="border-b border-ink-60/10">
                    <td className="py-2">{d.student_name}</td>
                    <td className="py-2">
                      <Badge tone={d.status === "failed" ? "signal" : d.status === "read" ? "neutral" : "helix"}>{d.status}</Badge>
                    </td>
                    <td className="py-2 text-ink-60">{d.error_message ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Dialog>

      {toast && <Toast message={toast.message} type={toast.type} isOpen onClose={() => setToast(null)} />}
    </div>
  );
}
