"use client";

import { useState } from "react";
import type { PermissionMatrixResponse } from "@conceptdna/shared-types";
import { ApiError, setPermissionGrant } from "@/lib/api";
import { Toast } from "@/components/feedback/FeedbackComponents";

export default function RolesPermissionsClient({
  accessToken,
  initialMatrix,
}: {
  accessToken: string;
  initialMatrix: PermissionMatrixResponse;
}) {
  const [matrix, setMatrix] = useState(initialMatrix);
  const [pending, setPending] = useState<string | null>(null);
  const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);

  async function toggle(roleId: string, permissionId: string, currentlyGranted: boolean) {
    const cellKey = `${roleId}:${permissionId}`;
    setPending(cellKey);
    try {
      await setPermissionGrant(accessToken, { role_id: roleId, permission_id: permissionId, granted: !currentlyGranted });
      setMatrix((prev) => {
        const grants = { ...prev.grants };
        const current = grants[roleId] ?? [];
        grants[roleId] = currentlyGranted ? current.filter((id) => id !== permissionId) : [...current, permissionId];
        return { ...prev, grants };
      });
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    } finally {
      setPending(null);
    }
  }

  return (
    <div>
      <div className="overflow-x-auto rounded-md border border-ink-60/15">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-ink-60/15 bg-paper-muted/50 font-mono text-xs text-ink-60">
              <th className="px-4 py-3 font-normal">Module</th>
              {matrix.roles.map((r) => (
                <th key={r.id} className="px-4 py-3 text-center font-normal capitalize">
                  {r.name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-ink-60/10">
            {matrix.permissions.map((p) => (
              <tr key={p.id} className="hover:bg-ink-60/5">
                <td className="px-4 py-2.5 text-ink">{p.label}</td>
                {matrix.roles.map((r) => {
                  const granted = (matrix.grants[r.id] ?? []).includes(p.id);
                  const cellKey = `${r.id}:${p.id}`;
                  return (
                    <td key={r.id} className="px-4 py-2.5 text-center">
                      <input
                        type="checkbox"
                        checked={granted}
                        disabled={pending === cellKey}
                        onChange={() => toggle(r.id, p.id, granted)}
                        className="h-4 w-4 accent-helix disabled:opacity-50"
                      />
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {toast && <Toast message={toast.message} type={toast.type} isOpen onClose={() => setToast(null)} />}
    </div>
  );
}
