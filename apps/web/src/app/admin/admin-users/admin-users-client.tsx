"use client";

import { useState } from "react";
import type { AdminUserListItem } from "@conceptdna/shared-types";
import { ApiError, inviteAdmin, resetAdminPassword, updateAdminUser } from "@/lib/api";
import AdminDataTable, { type AdminDataTableColumn } from "@/components/admin/AdminDataTable";
import Badge from "@/components/Badge";
import Button from "@/components/Button";
import Dialog from "@/components/Dialog";
import Input from "@/components/Input";
import ConfirmDialog from "@/components/admin/ConfirmDialog";
import { Toast } from "@/components/feedback/FeedbackComponents";
import { UsersIcon } from "@/components/Icons";

export default function AdminUsersClient({
  accessToken,
  initialAdmins,
}: {
  accessToken: string;
  initialAdmins: AdminUserListItem[];
}) {
  const [admins, setAdmins] = useState(initialAdmins);
  const [inviteOpen, setInviteOpen] = useState(false);
  const [form, setForm] = useState({ email: "", full_name: "" });
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [inviteLink, setInviteLink] = useState<string | null>(null);
  const [resetLink, setResetLink] = useState<string | null>(null);
  const [deactivating, setDeactivating] = useState<AdminUserListItem | null>(null);
  const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);

  async function handleInvite() {
    setSaving(true);
    setFormError(null);
    try {
      if (!form.email.trim() || !form.full_name.trim()) throw new ApiError("Email and name are required.");
      const created = await inviteAdmin(accessToken, form);
      setAdmins((prev) => [created.admin, ...prev]);
      setInviteLink(created.invite_link);
      setForm({ email: "", full_name: "" });
      setInviteOpen(false);
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : "Something went wrong.");
    } finally {
      setSaving(false);
    }
  }

  async function handleToggleActive(admin: AdminUserListItem) {
    if (admin.is_active) {
      setDeactivating(admin);
      return;
    }
    try {
      const updated = await updateAdminUser(accessToken, admin.id, { is_active: true });
      setAdmins((prev) => prev.map((a) => (a.id === updated.id ? updated : a)));
      setToast({ message: "Admin reactivated.", type: "success" });
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    }
  }

  async function confirmDeactivate() {
    if (!deactivating) return;
    try {
      const updated = await updateAdminUser(accessToken, deactivating.id, { is_active: false });
      setAdmins((prev) => prev.map((a) => (a.id === updated.id ? updated : a)));
      setToast({ message: "Admin deactivated.", type: "success" });
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    } finally {
      setDeactivating(null);
    }
  }

  async function handleResetPassword(admin: AdminUserListItem) {
    try {
      const { reset_link } = await resetAdminPassword(accessToken, admin.id);
      setResetLink(reset_link);
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    }
  }

  const columns: AdminDataTableColumn<AdminUserListItem>[] = [
    { key: "name", header: "Name", render: (a) => <span className="font-medium text-ink">{a.full_name}</span> },
    { key: "email", header: "Email", render: (a) => <span className="text-ink-60">{a.email}</span> },
    { key: "status", header: "Status", render: (a) => <Badge tone={a.is_active ? "helix" : "neutral"}>{a.is_active ? "Active" : "Deactivated"}</Badge> },
    { key: "created", header: "Created", render: (a) => new Date(a.created_at).toLocaleDateString("en-US") },
  ];

  return (
    <div>
      <div className="mb-4 flex justify-end">
        <Button onClick={() => setInviteOpen(true)}>Invite Admin</Button>
      </div>

      <AdminDataTable
        columns={columns}
        rows={admins}
        rowKey={(a) => a.id}
        emptyTitle="No admin accounts yet"
        emptyIcon={<UsersIcon size={24} />}
        rowActions={(a) => (
          <div className="flex justify-end gap-3">
            <button className="text-xs text-helix hover:underline" onClick={() => handleResetPassword(a)}>
              Reset password
            </button>
            <button
              className={`text-xs hover:underline ${a.is_active ? "text-signal" : "text-helix"}`}
              onClick={() => handleToggleActive(a)}
            >
              {a.is_active ? "Deactivate" : "Reactivate"}
            </button>
          </div>
        )}
      />

      <Dialog
        isOpen={inviteOpen}
        onClose={() => setInviteOpen(false)}
        title="Invite Admin"
        description="Admin accounts are not self-serve — this generates a real invite link to relay manually."
        primaryAction={{ label: "Invite", onClick: handleInvite, loading: saving }}
        secondaryAction={{ label: "Cancel", onClick: () => setInviteOpen(false), variant: "secondary" }}
      >
        <div className="space-y-4">
          {formError && <p className="text-sm text-signal">{formError}</p>}
          <Input label="Full name" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
          <Input label="Email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
        </div>
      </Dialog>

      <Dialog isOpen={inviteLink !== null} onClose={() => setInviteLink(null)} title="Invite link" size="lg">
        <p className="text-sm text-ink-60">No email provider is wired up yet — copy this link and relay it to the new admin yourself.</p>
        <p className="mt-3 break-all rounded bg-paper-muted p-3 font-mono text-xs text-ink">{inviteLink}</p>
      </Dialog>

      <Dialog isOpen={resetLink !== null} onClose={() => setResetLink(null)} title="Password reset link" size="lg">
        <p className="text-sm text-ink-60">Copy this link and relay it to the admin yourself.</p>
        <p className="mt-3 break-all rounded bg-paper-muted p-3 font-mono text-xs text-ink">{resetLink}</p>
      </Dialog>

      <ConfirmDialog
        isOpen={deactivating !== null}
        onClose={() => setDeactivating(null)}
        onConfirm={confirmDeactivate}
        title="Deactivate this admin?"
        description={`"${deactivating?.full_name}" will immediately lose access to the admin panel. You can reactivate them any time.`}
        confirmLabel="Deactivate"
        danger
      />

      {toast && <Toast message={toast.message} type={toast.type} isOpen onClose={() => setToast(null)} />}
    </div>
  );
}
