"use client";

import { useEffect, useState } from "react";
import type { AuditLogItem } from "@conceptdna/shared-types";
import { ApiError, listAuditLogs } from "@/lib/api";
import AdminDataTable, { type AdminDataTableColumn } from "@/components/admin/AdminDataTable";
import Input from "@/components/Input";
import Dialog from "@/components/Dialog";
import { ClipboardListIcon } from "@/components/Icons";

export default function AuditLogsClient({ accessToken }: { accessToken: string }) {
  const [actionFilter, setActionFilter] = useState("");
  const [entityTypeFilter, setEntityTypeFilter] = useState("");
  const [page, setPage] = useState(1);
  const [result, setResult] = useState<{ data: { items: AuditLogItem[]; total: number; page_size: number } | null; error: string | null }>({
    data: null, error: null,
  });
  const [detail, setDetail] = useState<AuditLogItem | null>(null);
  const loading = result.data === null && result.error === null;

  useEffect(() => {
    let cancelled = false;
    // eslint-disable-next-line react-hooks/set-state-in-effect -- clears stale data before the filter/page-driven refetch below
    setResult({ data: null, error: null });
    listAuditLogs(accessToken, { action: actionFilter || undefined, entity_type: entityTypeFilter || undefined, page, page_size: 25 })
      .then((res) => {
        if (!cancelled) setResult({ data: res, error: null });
      })
      .catch((err) => {
        if (!cancelled) setResult({ data: null, error: err instanceof ApiError ? err.message : "Could not load audit logs." });
      });
    return () => {
      cancelled = true;
    };
  }, [accessToken, actionFilter, entityTypeFilter, page]);

  const columns: AdminDataTableColumn<AuditLogItem>[] = [
    {
      key: "action",
      header: "Action",
      render: (log) => (
        <button className="text-left hover:text-helix" onClick={() => setDetail(log)}>
          <div className="font-mono text-xs text-ink">{log.action}</div>
          <div className="text-xs text-ink-60">
            {log.entity_type}
            {log.entity_id ? ` — ${log.entity_id.slice(0, 8)}…` : ""}
          </div>
        </button>
      ),
    },
    { key: "actor", header: "Actor", render: (log) => log.actor_name },
    { key: "created", header: "When", render: (log) => new Date(log.created_at).toLocaleString("en-US") },
  ];

  return (
    <div>
      <div className="mb-4 flex gap-3">
        <Input
          placeholder="Filter by action (e.g. student.deactivate)"
          value={actionFilter}
          onChange={(e) => {
            setActionFilter(e.target.value);
            setPage(1);
          }}
        />
        <Input
          placeholder="Filter by entity type (e.g. profile)"
          value={entityTypeFilter}
          onChange={(e) => {
            setEntityTypeFilter(e.target.value);
            setPage(1);
          }}
        />
      </div>

      <AdminDataTable
        columns={columns}
        rows={result.data?.items ?? []}
        rowKey={(log) => log.id}
        loading={loading}
        error={result.error}
        emptyTitle="No audit log entries found"
        emptyIcon={<ClipboardListIcon size={24} />}
        page={result.data ? page : undefined}
        pageSize={result.data?.page_size}
        total={result.data?.total}
        onPageChange={setPage}
      />

      <Dialog isOpen={detail !== null} onClose={() => setDetail(null)} title={detail?.action} size="lg">
        {detail && (
          <div className="space-y-3 text-sm">
            <p><span className="text-ink-60">Actor:</span> {detail.actor_name}</p>
            <p><span className="text-ink-60">Entity:</span> {detail.entity_type} {detail.entity_id ?? ""}</p>
            <p><span className="text-ink-60">When:</span> {new Date(detail.created_at).toLocaleString("en-US")}</p>
            <div>
              <p className="mb-1 text-ink-60">Details</p>
              <pre className="max-h-64 overflow-auto whitespace-pre-wrap rounded bg-paper-muted p-3 text-xs text-ink-60">
                {detail.details ? JSON.stringify(detail.details, null, 2) : "—"}
              </pre>
            </div>
          </div>
        )}
      </Dialog>
    </div>
  );
}
