import React from "react";
import { Card } from "@/components/Card";
import Loading from "@/components/Loading";
import ErrorState from "@/components/ErrorState";
import EmptyState from "@/components/EmptyState";
import Pagination from "@/components/Pagination";

export interface AdminDataTableColumn<T> {
  key: string;
  header: string;
  render: (row: T) => React.ReactNode;
  className?: string;
}

export interface AdminDataTableProps<T> {
  columns: AdminDataTableColumn<T>[];
  rows: T[];
  rowKey: (row: T) => string;
  loading?: boolean;
  error?: string | null;
  onRetry?: () => void;
  emptyTitle?: string;
  emptyDescription?: string;
  emptyIcon?: React.ReactNode;
  // Omit page/pageSize/total/onPageChange for an unpaginated table.
  page?: number;
  pageSize?: number;
  total?: number;
  onPageChange?: (page: number) => void;
  rowActions?: (row: T) => React.ReactNode;
  onRowClick?: (row: T) => void;
}

/**
 * Server-paginated admin table — column config, row actions, and
 * loading/error/empty states in one place (ADMIN_PANEL_BUILD.md Phase 2),
 * so every future CRUD page (Subjects, Chapters, Students, Batches, …)
 * doesn't hand-roll its own <table> the way Dashboard/Uploads/Failed Jobs
 * did. Reuses the existing Loading/ErrorState/EmptyState/Pagination
 * components rather than a second set of presentational primitives.
 */
export default function AdminDataTable<T>({
  columns,
  rows,
  rowKey,
  loading = false,
  error = null,
  onRetry,
  emptyTitle = "Nothing here yet",
  emptyDescription = "No records match the current filters.",
  emptyIcon,
  page,
  pageSize,
  total,
  onPageChange,
  rowActions,
  onRowClick,
}: AdminDataTableProps<T>) {
  if (loading) return <Loading message="Loading…" />;
  if (error) return <ErrorState message={error} onRetry={onRetry} />;
  if (rows.length === 0) {
    return <EmptyState title={emptyTitle} description={emptyDescription} icon={emptyIcon} />;
  }

  const paginated = page !== undefined && pageSize !== undefined && total !== undefined && onPageChange;

  return (
    <div className="space-y-4">
      <Card padding="none" className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-ink-60/15 bg-paper-muted/50 text-ink-60 font-mono text-xs">
                {columns.map((col) => (
                  <th key={col.key} className={`py-3 px-4 font-normal first:px-6 ${col.className ?? ""}`}>
                    {col.header}
                  </th>
                ))}
                {rowActions && <th className="py-3 px-4 font-normal text-right">Actions</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-ink-60/10">
              {rows.map((row) => (
                <tr
                  key={rowKey(row)}
                  className={`hover:bg-ink-60/5 transition-colors ${onRowClick ? "cursor-pointer" : ""}`}
                  onClick={onRowClick ? () => onRowClick(row) : undefined}
                >
                  {columns.map((col) => (
                    <td key={col.key} className={`py-3 px-4 first:px-6 ${col.className ?? ""}`}>
                      {col.render(row)}
                    </td>
                  ))}
                  {rowActions && (
                    <td className="py-3 px-4 text-right" onClick={(e) => e.stopPropagation()}>
                      {rowActions(row)}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
      {paginated && <Pagination page={page} pageSize={pageSize} total={total} onPageChange={onPageChange} />}
    </div>
  );
}
