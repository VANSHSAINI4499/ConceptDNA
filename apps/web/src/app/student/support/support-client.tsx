"use client";

import { useState } from "react";
import type { TicketDetail, TicketListItem } from "@conceptdna/shared-types";
import { ApiError, createMyTicket, getMyTicket, replyToMyTicket } from "@/lib/api";
import { Card, CardHeader, CardTitle, CardDescription } from "@/components/Card";
import Button from "@/components/Button";
import Badge from "@/components/Badge";
import Dialog from "@/components/Dialog";
import Input from "@/components/Input";
import Select from "@/components/Select";
import { Textarea } from "@/components/forms/FormControls";
import EmptyState from "@/components/EmptyState";
import { Toast } from "@/components/feedback/FeedbackComponents";
import { TicketIcon } from "@/components/Icons";

const STATUS_TONE = { open: "signal", in_progress: "helix", resolved: "neutral", closed: "neutral" } as const;

export default function SupportClient({
  accessToken,
  initialTickets,
}: {
  accessToken: string;
  initialTickets: TicketListItem[];
}) {
  const [tickets, setTickets] = useState(initialTickets);
  const [createOpen, setCreateOpen] = useState(false);
  const [form, setForm] = useState({ subject: "", body: "", priority: "medium" });
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [detail, setDetail] = useState<TicketDetail | null>(null);
  const [reply, setReply] = useState("");
  const [sendingReply, setSendingReply] = useState(false);
  const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);

  async function handleCreate() {
    setSaving(true);
    setFormError(null);
    try {
      if (!form.subject.trim() || !form.body.trim()) throw new ApiError("Subject and description are required.");
      const created = await createMyTicket(accessToken, form);
      setTickets((prev) => [created, ...prev]);
      setCreateOpen(false);
      setForm({ subject: "", body: "", priority: "medium" });
      setToast({ message: "Ticket submitted.", type: "success" });
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Something went wrong.");
    } finally {
      setSaving(false);
    }
  }

  async function openTicket(id: string) {
    try {
      const full = await getMyTicket(accessToken, id);
      setDetail(full);
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Could not load ticket.", type: "error" });
    }
  }

  async function handleReply() {
    if (!detail || !reply.trim()) return;
    setSendingReply(true);
    try {
      const updated = await replyToMyTicket(accessToken, detail.id, { body: reply.trim() });
      setDetail(updated);
      setTickets((prev) => prev.map((t) => (t.id === updated.id ? updated : t)));
      setReply("");
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    } finally {
      setSendingReply(false);
    }
  }

  return (
    <div>
      <div className="mb-4 flex justify-end">
        <Button onClick={() => setCreateOpen(true)}>New Ticket</Button>
      </div>

      {tickets.length === 0 ? (
        <EmptyState
          title="No support tickets yet"
          description="Raise a ticket if something's not working or you have a question."
          icon={<TicketIcon size={24} />}
        />
      ) : (
        <div className="space-y-3">
          {tickets.map((t) => (
            <Card key={t.id} className="cursor-pointer" onClick={() => openTicket(t.id)}>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle as="h3" className="text-base">
                    {t.subject}
                  </CardTitle>
                  <Badge tone={STATUS_TONE[t.status]}>{t.status.replace("_", " ")}</Badge>
                </div>
                <CardDescription>Opened {new Date(t.created_at).toLocaleDateString("en-US")}</CardDescription>
              </CardHeader>
            </Card>
          ))}
        </div>
      )}

      <Dialog
        isOpen={createOpen}
        onClose={() => setCreateOpen(false)}
        title="New Support Ticket"
        primaryAction={{ label: "Submit", onClick: handleCreate, loading: saving }}
        secondaryAction={{ label: "Cancel", onClick: () => setCreateOpen(false), variant: "secondary" }}
      >
        <div className="space-y-4">
          {formError && <p className="text-sm text-signal">{formError}</p>}
          <Input label="Subject" value={form.subject} onChange={(e) => setForm({ ...form, subject: e.target.value })} />
          <Select
            label="Priority"
            options={[
              { value: "low", label: "Low" },
              { value: "medium", label: "Medium" },
              { value: "high", label: "High" },
              { value: "urgent", label: "Urgent" },
            ]}
            value={form.priority}
            onChange={(e) => setForm({ ...form, priority: e.target.value })}
          />
          <Textarea
            label="Describe the issue"
            value={form.body}
            onChange={(e) => setForm({ ...form, body: e.target.value })}
          />
        </div>
      </Dialog>

      <Dialog isOpen={detail !== null} onClose={() => setDetail(null)} title={detail?.subject} size="lg">
        {detail && (
          <div className="space-y-4">
            <Badge tone={STATUS_TONE[detail.status]}>{detail.status.replace("_", " ")}</Badge>
            <div className="max-h-80 space-y-3 overflow-y-auto rounded-md border border-ink-60/15 p-4">
              {detail.messages.map((m) => (
                <div key={m.id} className={m.sender_role === "student" ? "text-right" : ""}>
                  <div
                    className={`inline-block max-w-[80%] rounded-md px-3 py-2 text-sm ${
                      m.sender_role === "student" ? "bg-helix/10 text-ink" : "bg-paper-muted text-ink"
                    }`}
                  >
                    <div className="text-xs font-medium text-ink-60">{m.sender_role === "student" ? "You" : m.sender_name}</div>
                    <div>{m.body}</div>
                  </div>
                </div>
              ))}
            </div>
            {detail.status !== "closed" && (
              <>
                <Textarea value={reply} onChange={(e) => setReply(e.target.value)} placeholder="Type a reply…" />
                <div className="flex justify-end">
                  <Button onClick={handleReply} loading={sendingReply} disabled={!reply.trim()}>
                    Reply
                  </Button>
                </div>
              </>
            )}
          </div>
        )}
      </Dialog>

      {toast && <Toast message={toast.message} type={toast.type} isOpen onClose={() => setToast(null)} />}
    </div>
  );
}
