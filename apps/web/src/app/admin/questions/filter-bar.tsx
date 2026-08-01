"use client";

import { useState } from "react";
import type { QuestionListFilters } from "@conceptdna/shared-types";
import QuestionsTable from "@/components/QuestionsTable";

const SUBJECTS = ["Physics", "Chemistry", "Botany", "Zoology"];
const DIFFICULTIES = ["easy", "medium", "hard"];
const STATUSES = ["pending_review", "approved", "rejected"];

const selectClass =
  "rounded border border-ink-60/30 bg-paper px-2 py-1.5 text-sm text-ink outline-none focus:border-helix";
const inputClass = selectClass + " min-w-[10rem]";

export default function FilterBar({ accessToken }: { accessToken: string }) {
  const [filters, setFilters] = useState<QuestionListFilters>({});

  function update(patch: Partial<QuestionListFilters>) {
    setFilters((prev) => ({ ...prev, ...patch }));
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
          onChange={(e) => update({ chapter: e.target.value || undefined })}
        />
        <input
          type="text"
          placeholder="Topic contains…"
          className={inputClass}
          onChange={(e) => update({ topic: e.target.value || undefined })}
        />
        <input
          type="text"
          placeholder="Search question text…"
          className={inputClass}
          onChange={(e) => update({ search: e.target.value || undefined })}
        />
      </div>

      <div className="mt-6">
        <QuestionsTable accessToken={accessToken} filters={filters} />
      </div>
    </div>
  );
}
