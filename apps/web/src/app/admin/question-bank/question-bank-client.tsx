"use client";

import { useState } from "react";
import type { QuestionListFilters } from "@conceptdna/shared-types";
import { ApiError, retireQuestion, unretireQuestion } from "@/lib/api";
import QuestionsTable from "@/components/QuestionsTable";
import FilterBar, { filterFieldClass } from "@/components/admin/FilterBar";
import { Toast } from "@/components/feedback/FeedbackComponents";

const SUBJECTS = ["Physics", "Chemistry", "Botany", "Zoology"];
const DIFFICULTIES = ["easy", "medium", "hard"];

export default function QuestionBankClient({ accessToken }: { accessToken: string }) {
  const [filters, setFilters] = useState<QuestionListFilters>({ status: "approved", include_retired: false });
  const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);
  // Bumped after a retire/unretire to force QuestionsTable's effect to
  // refetch — filters/page alone wouldn't change.
  const [refreshKey, setRefreshKey] = useState(0);

  function update(patch: Partial<QuestionListFilters>) {
    setFilters((prev) => ({ ...prev, ...patch }));
  }

  async function handleRetireToggle(questionId: string, currentlyRetired: boolean) {
    try {
      if (currentlyRetired) {
        await unretireQuestion(accessToken, questionId);
        setToast({ message: "Question unretired.", type: "success" });
      } else {
        await retireQuestion(accessToken, questionId);
        setToast({ message: "Question retired.", type: "success" });
      }
      setRefreshKey((k) => k + 1);
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    }
  }

  return (
    <div>
      <FilterBar className="mb-6">
        <select
          className={filterFieldClass}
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
          className={filterFieldClass}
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
        <input
          type="text"
          placeholder="Chapter contains…"
          className={filterFieldClass}
          defaultValue={filters.chapter ?? ""}
          onChange={(e) => update({ chapter: e.target.value || undefined })}
        />
        <input
          type="text"
          placeholder="Tag…"
          className={filterFieldClass}
          defaultValue={filters.tag ?? ""}
          onChange={(e) => update({ tag: e.target.value || undefined })}
        />
        <input
          type="text"
          placeholder="Search question text…"
          className={filterFieldClass + " min-w-[14rem]"}
          defaultValue={filters.search ?? ""}
          onChange={(e) => update({ search: e.target.value || undefined })}
        />
        <label className="flex items-center gap-2 text-sm text-ink-60">
          <input
            type="checkbox"
            checked={filters.include_retired ?? false}
            onChange={(e) => update({ include_retired: e.target.checked })}
          />
          Show retired
        </label>
      </FilterBar>

      <div key={refreshKey}>
        <QuestionsTable
          accessToken={accessToken}
          filters={filters}
          renderRowActions={(q) => (
            <button
              className={`text-xs hover:underline ${q.is_retired ? "text-helix" : "text-signal"}`}
              onClick={() => handleRetireToggle(q.id, q.is_retired)}
            >
              {q.is_retired ? "Unretire" : "Retire"}
            </button>
          )}
        />
      </div>

      {toast && <Toast message={toast.message} type={toast.type} isOpen onClose={() => setToast(null)} />}
    </div>
  );
}
