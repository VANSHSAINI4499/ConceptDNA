"use client";

import { useEffect, useState } from "react";
import type { TicketDetail, TicketListItem } from "@conceptdna/shared-types";
import { ApiError, adminGetTicket, adminListTickets, adminReplyToTicket, adminUpdateTicket } from "@/lib/api";
import AdminDataTable, { type AdminDataTableColumn } from "@/components/admin/AdminDataTable";
import Badge from "@/components/Badge";
import Button from "@/components/Button";
import Dialog from "@/components/Dialog";
import Select from "@/components/Select";
import { Textarea } from "@/components/forms/FormControls";
import { Toast } from "@/components/feedback/FeedbackComponents";
import { TicketIcon } from "@/components/Icons";

const STATUS_TONE = { open: "signal", in_progress: "helix", resolved: "neutral", closed: "neutral" } as const;
const PRIORITY_TONE = { urgent: "signal", high: "signal", medium: "neutral", low: "neutral" } as const;

const STATUS_OPTIONS = [
  { value: "", label: "All statuses" },
  { value: "open", label: "Open" },
  { value: "in_progress", label: "In progress" },
  { value: "resolved", label: "Resolved" },
  { value: "closed", label: "Closed" },
];
const PRIORITY_OPTIONS = [
  { value: "", label: "All priorities" },
  { value: "urgent", label: "Urgent" },
  { value: "high", label: "High" },
  { value: "medium", label: "Medium" },
  { value: "low", label: "Low" },
];

export default function SupportTicketsClient({ accessToken }: { accessToken: string }) {
  const [statusFilter, setStatusFilter] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("");
  const [page, setPage] = useState(1);
  const [result, setResult] = useState<{ data: { items: TicketListItem[]; total: number; page_size: number } | null; error: string | null }>({
    data: null, error: null,
  });
  const loading = result.data === null && result.error === null;

  const [detail, setDetail] = useState<TicketDetail | null>(null);
  const [reply, setReply] = useState("");
  const [sendingReply, setSendingReply] = useState(false);
  const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);

  useEffect(() => {
    let cancelled = false;
    // eslint-disable-next-line react-hooks/set-state-in-effect -- clears stale data before the filter/page-driven refetch below
    setResult({ data: null, error: null });
    adminListTickets(accessToken, { status: statusFilter || undefined, priority: priorityFilter || undefined, page, page_size: 20 })
      .then((res) => {
        if (!cancelled) setResult({ data: res, error: null });
      })
      .catch((err) => {
        if (!cancelled) setResult({ data: null, error: err instanceof ApiError ? err.message : "Could not load tickets." });
      });
    return () => {
      cancelled = true;
    };
  }, [accessToken, statusFilter, priorityFilter, page]);

  async function openTicket(id: string) {
    try {
      const full = await adminGetTicket(accessToken, id);
      setDetail(full);
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Could not load ticket.", type: "error" });
    }
  }

  async function handleReply() {
    if (!detail || !reply.trim()) return;
    setSendingReply(true);
    try {
      const updated = await adminReplyToTicket(accessToken, detail.id, { body: reply.trim() });
      setDetail(updated);
      setReply("");
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    } finally {
      setSendingReply(false);
    }
  }

  async function handleStatusChange(status: string) {
    if (!detail) return;
    try {
      const updated = await adminUpdateTicket(accessToken, detail.id, { status });
      setDetail(updated);
      setResult((prev) =>
        prev.data ? { ...prev, data: { ...prev.data, items: prev.data.items.map((t) => (t.id === updated.id ? updated : t)) } } : prev,
      );
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    }
  }

  const columns: AdminDataTableColumn<TicketListItem>[] = [
    {
      key: "subject",
      header: "Subject",
      render: (t) => (
        <button className="text-left hover:text-helix" onClick={() => openTicket(t.id)}>
          <div className="font-medium text-ink">{t.subject}</div>
          <div className="text-xs text-ink-60">{t.student_name}</div>
        </button>
      ),
    },
    { key: "status", header: "Status", render: (t) => <Badge tone={STATUS_TONE[t.status]}>{t.status}</Badge> },
    { key: "priority", header: "Priority", render: (t) => <Badge tone={PRIORITY_TONE[t.priority]}>{t.priority}</Badge> },
    { key: "assigned", header: "Assigned", render: (t) => t.assigned_to_name ?? "Unassigned" },
    { key: "sla", header: "SLA due", render: (t) => new Date(t.sla_due_at).toLocaleString("en-US") },
  ];

  return (
    <div>
      <div className="mb-4 flex justify-end gap-3">
        <Select
          options={STATUS_OPTIONS}
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setPage(1);
          }}
          className="max-w-[10rem]"
        />
        <Select
          options={PRIORITY_OPTIONS}
          value={priorityFilter}
          onChange={(e) => {
            setPriorityFilter(e.target.value);
            setPage(1);
          }}
          className="max-w-[10rem]"
        />
      </div>

      <AdminDataTable
        columns={columns}
        rows={result.data?.items ?? []}
        rowKey={(t) => t.id}
        loading={loading}
        error={result.error}
        emptyTitle="No tickets found"
        emptyIcon={<TicketIcon size={24} />}
        page={result.data ? page : undefined}
        pageSize={result.data?.page_size}
        total={result.data?.total}
        onPageChange={setPage}
      />

      <Dialog isOpen={detail !== null} onClose={() => setDetail(null)} title={detail?.subject} size="lg">
        {detail && (
          <div className="space-y-4">
            <div className="flex items-center gap-3">
              <Select
                options={STATUS_OPTIONS.filter((o) => o.value)}
                value={detail.status}
                onChange={(e) => handleStatusChange(e.target.value)}
                className="max-w-[10rem]"
              />
              <Badge tone={PRIORITY_TONE[detail.priority]}>{detail.priority}</Badge>
              <span className="text-xs text-ink-60">SLA due {new Date(detail.sla_due_at).toLocaleString("en-US")}</span>
            </div>

            <div className="max-h-80 space-y-3 overflow-y-auto rounded-md border border-ink-60/15 p-4">
              {detail.messages.map((m) => (
                <div key={m.id} className={m.sender_role === "admin" ? "text-right" : ""}>
                  <div
                    className={`inline-block max-w-[80%] rounded-md px-3 py-2 text-sm ${
                      m.sender_role === "admin" ? "bg-helix/10 text-ink" : "bg-paper-muted text-ink"
                    }`}
                  >
                    <div className="text-xs font-medium text-ink-60">{m.sender_name}</div>
                    <div>{m.body}</div>
                  </div>
                </div>
              ))}
            </div>

            <div className="flex gap-3">
              <Textarea value={reply} onChange={(e) => setReply(e.target.value)} placeholder="Type a reply…" />
            </div>
            <div className="flex justify-end">
              <Button onClick={handleReply} loading={sendingReply} disabled={!reply.trim()}>
                Reply
              </Button>
            </div>
          </div>
        )}
      </Dialog>

      {toast && <Toast message={toast.message} type={toast.type} isOpen onClose={() => setToast(null)} />}
    </div>
  );
}
