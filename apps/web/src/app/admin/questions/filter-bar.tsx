"use client";

import { useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import type { QuestionListFilters } from "@conceptdna/shared-types";
import QuestionsTable from "@/components/QuestionsTable";
import { filtersToQueryString, queryToFilters } from "@/lib/questionQueryParams";

const SUBJECTS = ["Physics", "Chemistry", "Botany", "Zoology"];
const DIFFICULTIES = ["easy", "medium", "hard"];
const STATUSES = ["pending_review", "approved", "rejected"];
// Keep in sync with QUESTION_SORT_COLUMNS in app/admin/router.py. "confidence"
// doubles as the default — sending it explicitly (rather than omitting
// sort_by) lets the direction toggle work uniformly for every field.
const SORT_FIELDS: { value: NonNullable<QuestionListFilters["sort_by"]>; label: string }[] = [
  { value: "confidence", label: "Confidence" },
  { value: "created_at", label: "Date added" },
  { value: "updated_at", label: "Last updated" },
  { value: "difficulty", label: "Difficulty" },
  { value: "subject", label: "Subject" },
  { value: "question_number", label: "Question #" },
];

const selectClass =
  "rounded border border-ink-60/30 bg-paper px-2 py-1.5 text-sm text-ink outline-none focus:border-helix";
const inputClass = selectClass + " min-w-[10rem]";

export default function FilterBar({ accessToken }: { accessToken: string }) {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  // Seeded from the URL (once) so returning here — e.g. via a question
  // detail page's "Back to Review queue" link — restores the exact filters
  // that were active, not a reset default set.
  const [filters, setFilters] = useState<QuestionListFilters>(() =>
    queryToFilters(Object.fromEntries(searchParams.entries())),
  );

  function update(patch: Partial<QuestionListFilters>) {
    const next = { ...filters, ...patch };
    setFilters(next);
    const qs = filtersToQueryString(next);
    router.replace(qs ? `${pathname}?${qs}` : pathname, { scroll: false });
  }

  return (
    <div>
      <div className="flex flex-wrap gap-3">
        <select
          className={selectClass}
          value={filters.subject ?? ""}
          onChange={(e) => update({ subject: e.target.value || undefined })}
        >
          <option value="">All subjects</option>
          {SUBJECTS.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>

        <select
          className={selectClass}
          value={filters.difficulty ?? ""}
          onChange={(e) => update({ difficulty: e.target.value || undefined })}
        >
          <option value="">All difficulties</option>
          {DIFFICULTIES.map((d) => (
            <option key={d} value={d}>
              {d}
            </option>
          ))}
        </select>

        <select
          className={selectClass}
          value={filters.status ?? ""}
          onChange={(e) => update({ status: e.target.value || undefined })}
        >
          <option value="">All statuses</option>
          {STATUSES.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>

        <input
          type="text"
          placeholder="Chapter contains…"
          className={inputClass}
          defaultValue={filters.chapter ?? ""}
          onChange={(e) => update({ chapter: e.target.value || undefined })}
        />
        <input
          type="text"
          placeholder="Topic contains…"
          className={inputClass}
          defaultValue={filters.topic ?? ""}
          onChange={(e) => update({ topic: e.target.value || undefined })}
        />
        <input
          type="text"
          placeholder="Search question text…"
          className={inputClass}
          defaultValue={filters.search ?? ""}
          onChange={(e) => update({ search: e.target.value || undefined })}
        />

        <div className="flex items-center gap-1.5">
          <select
            className={selectClass}
            value={filters.sort_by ?? "confidence"}
            onChange={(e) => update({ sort_by: e.target.value as QuestionListFilters["sort_by"] })}
          >
            {SORT_FIELDS.map((f) => (
              <option key={f.value} value={f.value}>
                Sort: {f.label}
              </option>
            ))}
          </select>
          <button
            type="button"
            title={filters.sort_dir === "desc" ? "Descending" : "Ascending"}
            className={selectClass + " font-mono"}
            onClick={() => update({ sort_dir: filters.sort_dir === "desc" ? "asc" : "desc" })}
          >
            {filters.sort_dir === "desc" ? "↓" : "↑"}
          </button>
        </div>
      </div>

      <div className="mt-6">
        <QuestionsTable accessToken={accessToken} filters={filters} />
      </div>
    </div>
  );
}
