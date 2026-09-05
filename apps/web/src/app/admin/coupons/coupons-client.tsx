"use client";

import { useEffect, useState } from "react";
import type { CouponRedemptionItem, CouponResponse, PlanResponse } from "@conceptdna/shared-types";
import { ApiError, createCoupon, listCouponRedemptions, updateCoupon } from "@/lib/api";
import AdminDataTable, { type AdminDataTableColumn } from "@/components/admin/AdminDataTable";
import Button from "@/components/Button";
import Badge from "@/components/Badge";
import Dialog from "@/components/Dialog";
import ConfirmDialog from "@/components/admin/ConfirmDialog";
import Input from "@/components/Input";
import Select from "@/components/Select";
import { Toast } from "@/components/feedback/FeedbackComponents";
import { TagIcon } from "@/components/Icons";

interface FormState {
  code: string;
  discount_type: "percent" | "flat";
  discount_value: string;
  valid_until: string;
  usage_limit: string;
  per_student_limit: string;
  plan_code: string;
}

const EMPTY_FORM: FormState = {
  code: "",
  discount_type: "percent",
  discount_value: "",
  valid_until: "",
  usage_limit: "",
  per_student_limit: "1",
  plan_code: "",
};

export default function CouponsClient({
  accessToken,
  initialCoupons,
  plans,
}: {
  accessToken: string;
  initialCoupons: CouponResponse[];
  plans: PlanResponse[];
}) {
  const [coupons, setCoupons] = useState(initialCoupons);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [deactivating, setDeactivating] = useState<CouponResponse | null>(null);
  const [viewing, setViewing] = useState<CouponResponse | null>(null);
  const [redemptions, setRedemptions] = useState<CouponRedemptionItem[] | null>(null);
  const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);

  const planNameByCode = new Map(plans.map((p) => [p.code, p.name]));

  useEffect(() => {
    if (!viewing) {
      // eslint-disable-next-line react-hooks/set-state-in-effect -- resetting derived state when the dialog closes, not a render loop
      setRedemptions(null);
      return;
    }
    let cancelled = false;
    listCouponRedemptions(accessToken, viewing.id, { page_size: 50 })
      .then((res) => {
        if (!cancelled) setRedemptions(res.items);
      })
      .catch(() => {
        if (!cancelled) setRedemptions([]);
      });
    return () => {
      cancelled = true;
    };
  }, [accessToken, viewing]);

  function openCreate() {
    setForm(EMPTY_FORM);
    setFormError(null);
    setDialogOpen(true);
  }

  async function handleSave() {
    setSaving(true);
    setFormError(null);
    try {
      const discountValue = Number(form.discount_value);
      if (!form.code.trim()) throw new ApiError("A code is required.");
      if (!Number.isFinite(discountValue) || discountValue <= 0) {
        throw new ApiError("Enter a valid discount value.");
      }
      const created = await createCoupon(accessToken, {
        code: form.code.trim().toUpperCase(),
        discount_type: form.discount_type,
        discount_value: discountValue,
        valid_until: form.valid_until ? new Date(form.valid_until).toISOString() : null,
        usage_limit: form.usage_limit ? Number(form.usage_limit) : null,
        per_student_limit: form.per_student_limit ? Number(form.per_student_limit) : 1,
        plan_code: form.plan_code || null,
      });
      setCoupons((prev) => [created, ...prev]);
      setToast({ message: "Coupon created.", type: "success" });
      setDialogOpen(false);
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Something went wrong.");
    } finally {
      setSaving(false);
    }
  }

  async function handleToggleActive(coupon: CouponResponse) {
    if (coupon.is_active) {
      setDeactivating(coupon);
      return;
    }
    try {
      const updated = await updateCoupon(accessToken, coupon.id, { is_active: true });
      setCoupons((prev) => prev.map((c) => (c.id === updated.id ? updated : c)));
      setToast({ message: "Coupon reactivated.", type: "success" });
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    }
  }

  async function confirmDeactivate() {
    if (!deactivating) return;
    try {
      const updated = await updateCoupon(accessToken, deactivating.id, { is_active: false });
      setCoupons((prev) => prev.map((c) => (c.id === updated.id ? updated : c)));
      setToast({ message: "Coupon deactivated.", type: "success" });
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    } finally {
      setDeactivating(null);
    }
  }

  const columns: AdminDataTableColumn<CouponResponse>[] = [
    { key: "code", header: "Code", render: (c) => <span className="font-mono font-medium text-ink">{c.code}</span> },
    {
      key: "discount",
      header: "Discount",
      render: (c) => (c.discount_type === "percent" ? `${c.discount_value}%` : `₹${c.discount_value}`),
    },
    { key: "plan", header: "Plan", render: (c) => (c.plan_code ? (planNameByCode.get(c.plan_code) ?? c.plan_code) : "Any plan") },
    {
      key: "usage",
      header: "Redeemed",
      render: (c) => (
        <button className="font-mono text-ink-60 hover:text-helix hover:underline" onClick={() => setViewing(c)}>
          {c.redemption_count}
          {c.usage_limit !== null ? ` / ${c.usage_limit}` : ""}
        </button>
      ),
    },
    {
      key: "valid",
      header: "Valid until",
      render: (c) => (c.valid_until ? new Date(c.valid_until).toLocaleDateString("en-US") : "No expiry"),
    },
    {
      key: "status",
      header: "Status",
      render: (c) => <Badge tone={c.is_active ? "helix" : "neutral"}>{c.is_active ? "Active" : "Inactive"}</Badge>,
    },
  ];

  return (
    <div>
      <div className="flex justify-end mb-4">
        <Button onClick={openCreate}>New Coupon</Button>
      </div>

      <AdminDataTable
        columns={columns}
        rows={coupons}
        rowKey={(c) => c.id}
        emptyTitle="No coupons yet"
        emptyDescription="Create a discount code to offer at checkout."
        emptyIcon={<TagIcon size={24} />}
        rowActions={(c) => (
          <div className="flex justify-end gap-3">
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
        isOpen={dialogOpen}
        onClose={() => setDialogOpen(false)}
        title="New Coupon"
        primaryAction={{ label: "Create", onClick: handleSave, loading: saving }}
        secondaryAction={{ label: "Cancel", onClick: () => setDialogOpen(false), variant: "secondary" }}
      >
        <div className="space-y-4">
          {formError && <p className="text-sm text-signal">{formError}</p>}
          <Input
            label="Code"
            value={form.code}
            onChange={(e) => setForm({ ...form, code: e.target.value })}
            placeholder="SAVE20"
          />
          <div className="grid grid-cols-2 gap-3">
            <Select
              label="Discount type"
              options={[
                { value: "percent", label: "Percent off" },
                { value: "flat", label: "Flat amount off (₹)" },
              ]}
              value={form.discount_type}
              onChange={(e) => setForm({ ...form, discount_type: e.target.value as "percent" | "flat" })}
            />
            <Input
              label={form.discount_type === "percent" ? "Percent (1-100)" : "Amount (₹)"}
              type="number"
              value={form.discount_value}
              onChange={(e) => setForm({ ...form, discount_value: e.target.value })}
            />
          </div>
          <Select
            label="Restrict to plan"
            options={[{ value: "", label: "Any plan" }, ...plans.map((p) => ({ value: p.code, label: p.name }))]}
            value={form.plan_code}
            onChange={(e) => setForm({ ...form, plan_code: e.target.value })}
          />
          <div className="grid grid-cols-2 gap-3">
            <Input
              label="Usage limit (optional)"
              type="number"
              value={form.usage_limit}
              onChange={(e) => setForm({ ...form, usage_limit: e.target.value })}
              placeholder="Unlimited"
            />
            <Input
              label="Per-student limit"
              type="number"
              value={form.per_student_limit}
              onChange={(e) => setForm({ ...form, per_student_limit: e.target.value })}
            />
          </div>
          <Input
            label="Valid until (optional)"
            type="date"
            value={form.valid_until}
            onChange={(e) => setForm({ ...form, valid_until: e.target.value })}
          />
        </div>
      </Dialog>

      <Dialog isOpen={viewing !== null} onClose={() => setViewing(null)} title={`Redemptions — ${viewing?.code}`} size="lg">
        {redemptions === null && <p className="text-sm text-ink-60">Loading…</p>}
        {redemptions !== null && redemptions.length === 0 && (
          <p className="text-sm text-ink-60">No redemptions yet.</p>
        )}
        {redemptions !== null && redemptions.length > 0 && (
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-ink-60/20 text-ink-60">
                <th className="py-2 font-normal">Student</th>
                <th className="py-2 font-normal">Redeemed</th>
              </tr>
            </thead>
            <tbody>
              {redemptions.map((r) => (
                <tr key={r.id} className="border-b border-ink-60/10">
                  <td className="py-2">{r.student_name}</td>
                  <td className="py-2 text-ink-60">{new Date(r.redeemed_at).toLocaleString("en-US")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Dialog>

      <ConfirmDialog
        isOpen={deactivating !== null}
        onClose={() => setDeactivating(null)}
        onConfirm={confirmDeactivate}
        title="Deactivate this coupon?"
        description={`"${deactivating?.code}" will stop working at checkout immediately. Past redemptions are unaffected, and you can reactivate it any time.`}
        confirmLabel="Deactivate"
        danger
      />

      {toast && <Toast message={toast.message} type={toast.type} isOpen onClose={() => setToast(null)} />}
    </div>
  );
}
