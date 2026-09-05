"use client";

import { useEffect, useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import type { PaginatedQuestions, QuestionListFilters } from "@conceptdna/shared-types";
import { listQuestions } from "@/lib/api";
import { filtersToQueryString } from "@/lib/questionQueryParams";
import Badge from "./Badge";
import Pagination from "./Pagination";

const STATUS_TONE = {
  draft: "neutral",
  extracted: "neutral",
  pending_review: "signal",
  approved: "helix",
  rejected: "neutral",
} as const;

const CROP_SOURCE_TONE = {
  embedded: "helix",
  yolo: "helix",
  full_page: "neutral",
  manual: "neutral",
} as const;

export default function QuestionsTable({
  accessToken,
  filters,
  renderRowActions,
}: {
  accessToken: string;
  filters: QuestionListFilters;
  // Optional actions column (e.g. Question Bank's retire/unretire) — omit
  // for the existing Review Queue usage, unchanged.
  renderRowActions?: (question: PaginatedQuestions["items"][number]) => ReactNode;
}) {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  // Seeded from the URL so a page other than 1 survives navigating to a
  // question and back via "Back to Review queue".
  const [page, setPage] = useState(() => Number(searchParams.get("page")) || 1);

  // Filters changing (e.g. a search box) should reset to page 1, not keep an
  // out-of-range page from the previous filter set. Adjusted during render
  // (React's recommended pattern for state depending on a prop change),
  // not in an effect — avoids a redundant extra commit.
  const filterKey = JSON.stringify(filters);
  const [prevFilterKey, setPrevFilterKey] = useState(filterKey);
  if (filterKey !== prevFilterKey) {
    setPrevFilterKey(filterKey);
    setPage(1);
  }

  function goToPage(next: number) {
    setPage(next);
    const qs = filtersToQueryString(filters, next);
    router.replace(qs ? `${pathname}?${qs}` : pathname, { scroll: false });
  }

  // `data`/`error` are only ever set from inside the promise callbacks below
  // (an async continuation, not synchronously in the effect body), and
  // "loading" is derived rather than stored — keeps this compliant with
  // react-hooks/set-state-in-effect without losing the loading indicator.
  const [result, setResult] = useState<{ data: PaginatedQuestions | null; error: string | null }>({
    data: null,
    error: null,
  });
  const loading = result.data === null && result.error === null;

  useEffect(() => {
    let cancelled = false;
    listQuestions(accessToken, { ...filters, page, page_size: 20 })
      .then((res) => {
        if (!cancelled) setResult({ data: res, error: null });
      })
      .catch((err) => {
        if (!cancelled) {
          setResult({ data: null, error: err instanceof Error ? err.message : "Could not load questions." });
        }
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [accessToken, filterKey, page]);

  const { data, error } = result;
  const rowQueryString = filtersToQueryString(filters, page);

  if (error) return <p className="text-sm text-signal">{error}</p>;

  return (
    <div>
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-ink-60/20 text-ink-60">
            <th className="py-2 font-normal">Q#</th>
            <th className="py-2 font-normal">Type</th>
            <th className="py-2 font-normal">Subject / Chapter / Topic</th>
            <th className="py-2 font-normal">Difficulty</th>
            <th className="py-2 font-normal">Status</th>
            <th className="py-2 font-normal">Confidence</th>
            <th className="py-2 font-normal">Models (extract / classify)</th>
            <th className="py-2 font-normal">Crop</th>
            {renderRowActions && <th className="py-2 font-normal text-right">Actions</th>}
          </tr>
        </thead>
        <tbody>
          {loading && (
            <tr>
              <td colSpan={renderRowActions ? 9 : 8} className="py-6 text-ink-60">
                Loading…
              </td>
            </tr>
          )}
          {!loading && data?.items.length === 0 && (
            <tr>
              <td colSpan={renderRowActions ? 9 : 8} className="py-6 text-ink-60">
                No questions match.
              </td>
            </tr>
          )}
          {!loading &&
            data?.items.map((q) => (
              <tr key={q.id} className="border-b border-ink-60/10 align-top">
                <td className="py-2">
                  <Link
                    href={rowQueryString ? `/admin/questions/${q.id}?${rowQueryString}` : `/admin/questions/${q.id}`}
                    className="text-helix underline"
                  >
                    {q.question_number ?? q.source_question_number ?? "—"}
                  </Link>
                  {q.needs_priority_review && (
                    <div className="mt-1">
                      <Badge tone="signal">Priority</Badge>
                    </div>
                  )}
                </td>
                <td className="py-2 text-ink-60">{q.question_type}</td>
                <td className="py-2">
                  {q.subject ?? <span className="text-ink-60">unclassified</span>}
                  {q.chapter && <div className="text-ink-60">{q.chapter}</div>}
                  {q.topic && <div className="text-ink-60">{q.topic}</div>}
                </td>
                <td className="py-2 text-ink-60">{q.difficulty ?? "—"}</td>
                <td className="py-2">
                  <Badge tone={STATUS_TONE[q.status]}>{q.status}</Badge>
                </td>
                <td className="py-2 font-mono text-ink-60">
                  {q.confidence_score !== null ? q.confidence_score.toFixed(2) : "—"}
                </td>
                <td className="py-2 text-ink-60">
                  <div>{q.extraction_model ?? "—"}</div>
                  <div>{q.classification_model ?? "—"}</div>
                </td>
                <td className="py-2">
                  {q.crop_source && <Badge tone={CROP_SOURCE_TONE[q.crop_source]}>{q.crop_source}</Badge>}
                </td>
                {renderRowActions && <td className="py-2 text-right">{renderRowActions(q)}</td>}
              </tr>
            ))}
        </tbody>
      </table>

      {data && (
        <div className="mt-4">
          <Pagination page={page} pageSize={data.page_size} total={data.total} onPageChange={goToPage} />
        </div>
      )}
    </div>
  );
}
