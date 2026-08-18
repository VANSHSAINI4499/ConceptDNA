"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import type { PaginatedQuestions } from "@conceptdna/shared-types";
import { listQuestions } from "@/lib/api";
import Badge from "@/components/Badge";
import Pagination from "@/components/Pagination";

const SEVERITY_TONE = {
  CRITICAL: "signal",
  MEDIUM: "neutral",
  LOW: "neutral",
} as const;

const STATUS_TONE = {
  flagged: "signal",
  resolved: "helix",
} as const;

export default function IntegrityReviewTable({ accessToken }: { accessToken: string }) {
  const [statusFilter, setStatusFilter] = useState<"flagged" | "resolved">("flagged");
  const [page, setPage] = useState(1);

  const [result, setResult] = useState<{ data: PaginatedQuestions | null; error: string | null }>({
    data: null,
    error: null,
  });
  const loading = result.data === null && result.error === null;

  useEffect(() => {
    let cancelled = false;
    listQuestions(accessToken, { integrity_status: statusFilter, page, page_size: 25 })
      .then((res) => {
        if (!cancelled) setResult({ data: res, error: null });
      })
      .catch((err) => {
        if (!cancelled) {
          setResult({
            data: null,
            error: err instanceof Error ? err.message : "Could not load flagged questions.",
          });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [accessToken, statusFilter, page]);

  const { data, error } = result;

  function switchStatus(next: "flagged" | "resolved") {
    setStatusFilter(next);
    setPage(1);
  }

  return (
    <div>
      <div className="flex gap-2">
        <button
          onClick={() => switchStatus("flagged")}
          className={`rounded px-3 py-1.5 text-sm ${
            statusFilter === "flagged" ? "bg-signal/10 text-signal" : "text-ink-60 hover:bg-ink-60/10"
          }`}
        >
          Flagged
        </button>
        <button
          onClick={() => switchStatus("resolved")}
          className={`rounded px-3 py-1.5 text-sm ${
            statusFilter === "resolved" ? "bg-helix/10 text-helix" : "text-ink-60 hover:bg-ink-60/10"
          }`}
        >
          Resolved
        </button>
      </div>

      {error && <p className="mt-4 text-sm text-signal">{error}</p>}

      <table className="mt-4 w-full text-left text-sm">
        <thead>
          <tr className="border-b border-ink-60/20 text-ink-60">
            <th className="py-2 font-normal">Q#</th>
            <th className="py-2 font-normal">Subject / Chapter / Topic</th>
            <th className="py-2 font-normal">Severity</th>
            <th className="py-2 font-normal">Answer-key confidence</th>
            <th className="py-2 font-normal">Status</th>
          </tr>
        </thead>
        <tbody>
          {loading && (
            <tr>
              <td colSpan={5} className="py-6 text-ink-60">
                Loading…
              </td>
            </tr>
          )}
          {!loading && data?.items.length === 0 && (
            <tr>
              <td colSpan={5} className="py-6 text-ink-60">
                No {statusFilter} questions.
              </td>
            </tr>
          )}
          {!loading &&
            data?.items.map((q) => (
              <tr key={q.id} className="border-b border-ink-60/10 align-top">
                <td className="py-2">
                  <Link href={`/admin/questions/${q.id}`} className="text-helix underline">
                    {q.source_question_number ?? "—"}
                  </Link>
                </td>
                <td className="py-2">
                  {q.subject ?? <span className="text-ink-60">unclassified</span>}
                  {q.chapter && <div className="text-ink-60">{q.chapter}</div>}
                  {q.topic && <div className="text-ink-60">{q.topic}</div>}
                </td>
                <td className="py-2">
                  {q.integrity_review_severity && (
                    <Badge
                      tone={
                        SEVERITY_TONE[q.integrity_review_severity as keyof typeof SEVERITY_TONE] ?? "neutral"
                      }
                    >
                      {q.integrity_review_severity}
                    </Badge>
                  )}
                </td>
                <td className="py-2 font-mono text-ink-60">
                  {q.answer_key_confidence !== null ? q.answer_key_confidence.toFixed(2) : "—"}
                </td>
                <td className="py-2">
                  {q.integrity_review_status && (
                    <Badge tone={STATUS_TONE[q.integrity_review_status]}>{q.integrity_review_status}</Badge>
                  )}
                </td>
              </tr>
            ))}
        </tbody>
      </table>

      {data && (
        <div className="mt-4">
          <Pagination page={page} pageSize={data.page_size} total={data.total} onPageChange={setPage} />
        </div>
      )}
    </div>
  );
}
