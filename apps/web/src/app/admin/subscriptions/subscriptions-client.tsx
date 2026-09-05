"use client";

import { useState } from "react";
import type { PlanResponse, StudentListItem } from "@conceptdna/shared-types";
import { ApiError, cancelSubscription, extendSubscription, grantSubscription, listStudents } from "@/lib/api";
import AdminDataTable, { type AdminDataTableColumn } from "@/components/admin/AdminDataTable";
import Badge from "@/components/Badge";
import Button from "@/components/Button";
import Dialog from "@/components/Dialog";
import Input from "@/components/Input";
import Select from "@/components/Select";
import { Toast } from "@/components/feedback/FeedbackComponents";
import { SearchIcon } from "@/components/Icons";

const PLAN_TONE = { none: "neutral", pending: "signal", active: "helix", expired: "signal" } as const;

type DialogState =
  | { mode: "grant"; student: StudentListItem }
  | { mode: "extend"; student: StudentListItem }
  | { mode: "cancel"; student: StudentListItem }
  | null;

export default function SubscriptionsClient({ accessToken, plans }: { accessToken: string; plans: PlanResponse[] }) {
  const [query, setQuery] = useState("");
  const [students, setStudents] = useState<StudentListItem[] | null>(null);
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [dialog, setDialog] = useState<DialogState>(null);
  const [planCode, setPlanCode] = useState("");
  const [days, setDays] = useState("30");
  const [reason, setReason] = useState("");
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);

  async function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!query.trim()) return;
    setSearching(true);
    setSearchError(null);
    try {
      const res = await listStudents(accessToken, { search: query.trim(), page_size: 20 });
      setStudents(res.items);
    } catch (err) {
      setSearchError(err instanceof ApiError ? err.message : "Could not search students.");
    } finally {
      setSearching(false);
    }
  }

  function updateStudent(id: string, patch: Partial<StudentListItem>) {
    setStudents((prev) => (prev ? prev.map((s) => (s.id === id ? { ...s, ...patch } : s)) : prev));
  }

  function openDialog(mode: "grant" | "extend" | "cancel", student: StudentListItem) {
    setDialog({ mode, student } as DialogState);
    setPlanCode(plans[0]?.code ?? "");
    setDays("30");
    setReason("");
    setFormError(null);
  }

  async function handleConfirm() {
    if (!dialog) return;
    if (!reason.trim()) {
      setFormError("A reason is required.");
      return;
    }
    setSaving(true);
    setFormError(null);
    try {
      if (dialog.mode === "grant") {
        const res = await grantSubscription(accessToken, dialog.student.id, { plan_code: planCode, reason: reason.trim() });
        updateStudent(dialog.student.id, { plan_status: res.plan_status, plan_name: res.plan_name, plan_expires_at: res.plan_expires_at });
        setToast({ message: "Subscription granted.", type: "success" });
      } else if (dialog.mode === "extend") {
        const daysNum = Number(days);
        if (!Number.isFinite(daysNum) || daysNum <= 0) throw new ApiError("Enter a valid number of days.");
        const res = await extendSubscription(accessToken, dialog.student.id, { days: daysNum, reason: reason.trim() });
        updateStudent(dialog.student.id, { plan_status: res.plan_status, plan_name: res.plan_name, plan_expires_at: res.plan_expires_at });
        setToast({ message: "Subscription extended.", type: "success" });
      } else {
        const res = await cancelSubscription(accessToken, dialog.student.id, { reason: reason.trim() });
        updateStudent(dialog.student.id, { plan_status: res.plan_status, plan_expires_at: res.plan_expires_at });
        setToast({ message: "Subscription cancelled.", type: "success" });
      }
      setDialog(null);
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Something went wrong.");
    } finally {
      setSaving(false);
    }
  }

  const columns: AdminDataTableColumn<StudentListItem>[] = [
    {
      key: "name",
      header: "Student",
      render: (s) => (
        <div>
          <div className="font-medium text-ink">{s.full_name}</div>
          <div className="text-xs text-ink-60">{s.email}</div>
        </div>
      ),
    },
    { key: "plan", header: "Plan", render: (s) => <Badge tone={PLAN_TONE[s.plan_status]}>{s.plan_status}</Badge> },
    { key: "plan_name", header: "Plan name", render: (s) => s.plan_name ?? "—" },
    {
      key: "expires",
      header: "Expires",
      render: (s) => (s.plan_expires_at ? new Date(s.plan_expires_at).toLocaleDateString("en-US") : "—"),
    },
  ];

  return (
    <div>
      <form onSubmit={handleSearch} className="flex gap-3">
        <Input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search by student name or email…"
          leftIcon={<SearchIcon size={16} />}
        />
        <Button type="submit" loading={searching}>
          Search
        </Button>
      </form>

      {searchError && <p className="mt-3 text-sm text-signal">{searchError}</p>}

      {students === null && !searching && (
        <p className="mt-6 text-sm text-ink-60">Search for a student to manage their subscription.</p>
      )}

      {students !== null && (
        <div className="mt-6">
          <AdminDataTable
            columns={columns}
            rows={students}
            rowKey={(s) => s.id}
            emptyTitle="No students found"
            emptyDescription="Try a different name or email."
            rowActions={(s) => (
              <div className="flex justify-end gap-3">
                {(s.plan_status === "none" || s.plan_status === "expired") && (
                  <button className="text-xs text-helix hover:underline" onClick={() => openDialog("grant", s)}>
                    Grant
                  </button>
                )}
                {s.plan_status === "active" && (
                  <>
                    <button className="text-xs text-helix hover:underline" onClick={() => openDialog("extend", s)}>
                      Extend
                    </button>
                    <button className="text-xs text-signal hover:underline" onClick={() => openDialog("cancel", s)}>
                      Cancel
                    </button>
                  </>
                )}
              </div>
            )}
          />
        </div>
      )}

      <Dialog
        isOpen={dialog !== null}
        onClose={() => setDialog(null)}
        title={
          dialog?.mode === "grant"
            ? "Grant subscription"
            : dialog?.mode === "extend"
              ? "Extend subscription"
              : "Cancel subscription"
        }
        description={dialog ? `${dialog.student.full_name} (${dialog.student.email})` : undefined}
        primaryAction={{
          label: dialog?.mode === "cancel" ? "Cancel subscription" : "Confirm",
          onClick: handleConfirm,
          variant: dialog?.mode === "cancel" ? "danger" : "primary",
          loading: saving,
        }}
        secondaryAction={{ label: "Close", onClick: () => setDialog(null), variant: "secondary" }}
      >
        <div className="space-y-4">
          {formError && <p className="text-sm text-signal">{formError}</p>}
          {dialog?.mode === "grant" && (
            <Select
              label="Plan"
              options={plans.map((p) => ({ value: p.code, label: `${p.name} — ₹${p.price_inr}` }))}
              value={planCode}
              onChange={(e) => setPlanCode(e.target.value)}
            />
          )}
          {dialog?.mode === "extend" && (
            <Input label="Days to add" type="number" value={days} onChange={(e) => setDays(e.target.value)} />
          )}
          <Input
            label="Reason"
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="Offline payment, support goodwill, etc."
          />
        </div>
      </Dialog>

      {toast && <Toast message={toast.message} type={toast.type} isOpen onClose={() => setToast(null)} />}
    </div>
  );
}
