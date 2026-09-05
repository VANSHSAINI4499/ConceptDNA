"use client";

import { useState } from "react";
import Link from "next/link";
import type { BatchResponse, StudentListItem } from "@conceptdna/shared-types";
import { ApiError, bulkAssignBatch } from "@/lib/api";
import AdminDataTable, { type AdminDataTableColumn } from "@/components/admin/AdminDataTable";
import { FilterChips } from "@/components/forms/FormControls";
import Badge from "@/components/Badge";
import Button from "@/components/Button";
import Select from "@/components/Select";
import { Toast } from "@/components/feedback/FeedbackComponents";
import { UsersIcon } from "@/components/Icons";

const PLAN_TONE = { none: "neutral", pending: "signal", active: "helix", expired: "signal" } as const;

export default function EnrollmentsClient({
  accessToken,
  initialStudents,
  batches,
}: {
  accessToken: string;
  initialStudents: StudentListItem[];
  batches: BatchResponse[];
}) {
  const [students, setStudents] = useState(initialStudents);
  const [filter, setFilter] = useState("all");
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [targetBatch, setTargetBatch] = useState("");
  const [assigning, setAssigning] = useState(false);
  const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);

  const visible = filter === "all" ? students : students.filter((s) => s.plan_status === filter);

  function toggle(id: string) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  async function handleBulkAssign() {
    if (selected.size === 0) return;
    setAssigning(true);
    try {
      await bulkAssignBatch(accessToken, { student_ids: Array.from(selected), batch_id: targetBatch || null });
      const batch = batches.find((b) => b.id === targetBatch);
      setStudents((prev) =>
        prev.map((s) =>
          selected.has(s.id) ? { ...s, batch_id: targetBatch || null, batch_name: batch?.name ?? null } : s,
        ),
      );
      setSelected(new Set());
      setToast({ message: `Assigned ${selected.size} student(s).`, type: "success" });
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    } finally {
      setAssigning(false);
    }
  }

  const columns: AdminDataTableColumn<StudentListItem>[] = [
    {
      key: "select",
      header: "",
      render: (s) => (
        <input type="checkbox" checked={selected.has(s.id)} onChange={() => toggle(s.id)} className="h-4 w-4" />
      ),
    },
    {
      key: "name",
      header: "Name",
      render: (s) => (
        <Link href={`/admin/students/${s.id}`} className="font-medium text-ink hover:text-helix transition-colors">
          {s.full_name}
        </Link>
      ),
    },
    { key: "batch", header: "Batch", render: (s) => s.batch_name ?? "Unassigned" },
    { key: "plan", header: "Plan", render: (s) => <Badge tone={PLAN_TONE[s.plan_status]}>{s.plan_status}</Badge> },
    {
      key: "expires",
      header: "Expires",
      render: (s) => (s.plan_expires_at ? new Date(s.plan_expires_at).toLocaleDateString("en-US") : "—"),
    },
  ];

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <FilterChips
          selected={filter}
          onChange={setFilter}
          options={[
            { label: "All", value: "all" },
            { label: "Active", value: "active" },
            { label: "Pending", value: "pending" },
            { label: "Expired", value: "expired" },
            { label: "No plan", value: "none" },
          ]}
        />

        {selected.size > 0 && (
          <div className="flex items-center gap-2">
            <span className="text-xs text-ink-60">{selected.size} selected</span>
            <Select
              options={[{ value: "", label: "Unassign batch" }, ...batches.map((b) => ({ value: b.id, label: b.name }))]}
              value={targetBatch}
              onChange={(e) => setTargetBatch(e.target.value)}
              className="min-w-[10rem]"
            />
            <Button size="sm" onClick={handleBulkAssign} loading={assigning}>
              Apply
            </Button>
          </div>
        )}
      </div>

      <AdminDataTable
        columns={columns}
        rows={visible}
        rowKey={(s) => s.id}
        emptyTitle="No students"
        emptyDescription="No students match this filter."
        emptyIcon={<UsersIcon size={24} />}
      />

      {toast && <Toast message={toast.message} type={toast.type} isOpen onClose={() => setToast(null)} />}
    </div>
  );
}
