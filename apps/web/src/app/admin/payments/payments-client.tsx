"use client";

import { useEffect, useState } from "react";
import type { AdminPaymentResponse } from "@conceptdna/shared-types";
import { ApiError, adminListPayments, refundPayment } from "@/lib/api";
import AdminDataTable, { type AdminDataTableColumn } from "@/components/admin/AdminDataTable";
import Badge from "@/components/Badge";
import Select from "@/components/Select";
import Input from "@/components/Input";
import Dialog from "@/components/Dialog";
import { Toast } from "@/components/feedback/FeedbackComponents";
import { DollarSignIcon } from "@/components/Icons";

const STATUS_TONE = { pending: "signal", successful: "helix", failed: "neutral" } as const;

const STATUS_OPTIONS = [
  { value: "", label: "All statuses" },
  { value: "pending", label: "Pending" },
  { value: "successful", label: "Successful" },
  { value: "failed", label: "Failed" },
];

export default function PaymentsClient({ accessToken }: { accessToken: string }) {
  const [statusFilter, setStatusFilter] = useState("");
  const [page, setPage] = useState(1);
  const [result, setResult] = useState<{
    data: { items: AdminPaymentResponse[]; total: number; page_size: number } | null;
    error: string | null;
  }>({ data: null, error: null });
  const [refunding, setRefunding] = useState<AdminPaymentResponse | null>(null);
  const [reason, setReason] = useState("");
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);
  const loading = result.data === null && result.error === null;

  useEffect(() => {
    let cancelled = false;
    // eslint-disable-next-line react-hooks/set-state-in-effect -- clears stale data before the filter/page-driven refetch below
    setResult({ data: null, error: null });
    adminListPayments(accessToken, { status: statusFilter || undefined, page, page_size: 20 })
      .then((res) => {
        if (!cancelled) setResult({ data: res, error: null });
      })
      .catch((err) => {
        if (!cancelled) {
          setResult({ data: null, error: err instanceof ApiError ? err.message : "Could not load payments." });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [accessToken, statusFilter, page]);

  function openRefund(payment: AdminPaymentResponse) {
    setRefunding(payment);
    setReason("");
    setFormError(null);
  }

  async function confirmRefund() {
    if (!refunding) return;
    if (!reason.trim()) {
      setFormError("A reason is required.");
      return;
    }
    setSaving(true);
    setFormError(null);
    try {
      const updated = await refundPayment(accessToken, refunding.id, { reason: reason.trim() });
      setResult((prev) =>
        prev.data
          ? { ...prev, data: { ...prev.data, items: prev.data.items.map((p) => (p.id === updated.id ? updated : p)) } }
          : prev,
      );
      setToast({ message: "Payment marked refunded.", type: "success" });
      setRefunding(null);
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Something went wrong.");
    } finally {
      setSaving(false);
    }
  }

  const columns: AdminDataTableColumn<AdminPaymentResponse>[] = [
    {
      key: "student",
      header: "Student",
      render: (p) => (
        <div>
          <div className="font-medium text-ink">{p.student_name}</div>
          <div className="text-xs text-ink-60">{p.student_email}</div>
        </div>
      ),
    },
    { key: "plan", header: "Plan", render: (p) => p.plan.name },
    { key: "amount", header: "Amount", render: (p) => <span className="font-mono">₹{p.amount_inr}</span> },
    { key: "coupon", header: "Coupon", render: (p) => (p.coupon_code ? <span className="font-mono text-ink-60">{p.coupon_code}</span> : "—") },
    {
      key: "status",
      header: "Status",
      render: (p) => (
        <div className="flex flex-col gap-1">
          <Badge tone={STATUS_TONE[p.status]}>{p.status}</Badge>
          {p.refunded_at && <Badge tone="signal">Refunded</Badge>}
        </div>
      ),
    },
    { key: "created", header: "Date", render: (p) => new Date(p.created_at).toLocaleDateString("en-US") },
  ];

  return (
    <div>
      <div className="mb-4 flex justify-end">
        <Select
          options={STATUS_OPTIONS}
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setPage(1);
          }}
          className="max-w-[10rem]"
        />
      </div>

      <AdminDataTable
        columns={columns}
        rows={result.data?.items ?? []}
        rowKey={(p) => p.id}
        loading={loading}
        error={result.error}
        emptyTitle="No payments found"
        emptyDescription="No transactions match the current filter."
        emptyIcon={<DollarSignIcon size={24} />}
        page={result.data ? page : undefined}
        pageSize={result.data?.page_size}
        total={result.data?.total}
        onPageChange={setPage}
        rowActions={(p) =>
          p.status === "successful" && !p.refunded_at ? (
            <button className="text-xs text-signal hover:underline" onClick={() => openRefund(p)}>
              Mark refunded
            </button>
          ) : null
        }
      />

      <Dialog
        isOpen={refunding !== null}
        onClose={() => setRefunding(null)}
        title="Mark payment refunded"
        description="Admin-recorded marker only — this does not call the payment gateway or move any money."
        primaryAction={{ label: "Mark refunded", onClick: confirmRefund, variant: "danger", loading: saving }}
        secondaryAction={{ label: "Cancel", onClick: () => setRefunding(null), variant: "secondary" }}
      >
        <div className="space-y-3">
          {formError && <p className="text-sm text-signal">{formError}</p>}
          <Input label="Reason" value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Student requested a refund" />
        </div>
      </Dialog>

      {toast && <Toast message={toast.message} type={toast.type} isOpen onClose={() => setToast(null)} />}
    </div>
  );
}
