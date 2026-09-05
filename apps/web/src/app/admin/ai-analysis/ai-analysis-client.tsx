"use client";

import { useState } from "react";
import type { StudentAiAnalysisDetail, StudentAiAnalysisListItem, StudentListItem } from "@conceptdna/shared-types";
import { ApiError, generateAiAnalysis, getAiAnalysis, listAiAnalyses, listStudents } from "@/lib/api";
import AdminDataTable, { type AdminDataTableColumn } from "@/components/admin/AdminDataTable";
import Badge from "@/components/Badge";
import Button from "@/components/Button";
import Dialog from "@/components/Dialog";
import Input from "@/components/Input";
import ConfirmDialog from "@/components/admin/ConfirmDialog";
import { Toast } from "@/components/feedback/FeedbackComponents";
import { SearchIcon, BrainIcon } from "@/components/Icons";

export default function AiAnalysisClient({ accessToken }: { accessToken: string }) {
  const [query, setQuery] = useState("");
  const [students, setStudents] = useState<StudentListItem[] | null>(null);
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);

  const [selected, setSelected] = useState<StudentListItem | null>(null);
  const [analyses, setAnalyses] = useState<StudentAiAnalysisListItem[] | null>(null);
  const [loadingAnalyses, setLoadingAnalyses] = useState(false);

  const [confirmingGenerate, setConfirmingGenerate] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [detail, setDetail] = useState<StudentAiAnalysisDetail | null>(null);
  const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);

  async function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!query.trim()) return;
    setSearching(true);
    setSearchError(null);
    try {
      const res = await listStudents(accessToken, { search: query.trim(), page_size: 20 });
      setStudents(res.items);
    } catch (err) {
      setSearchError(err instanceof ApiError ? err.message : "Could not search students.");
    } finally {
      setSearching(false);
    }
  }

  async function openStudent(student: StudentListItem) {
    setSelected(student);
    setLoadingAnalyses(true);
    try {
      const res = await listAiAnalyses(accessToken, { student_id: student.id, page_size: 20 });
      setAnalyses(res.items);
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Could not load analyses.", type: "error" });
    } finally {
      setLoadingAnalyses(false);
    }
  }

  async function confirmGenerate() {
    if (!selected) return;
    setGenerating(true);
    try {
      const created = await generateAiAnalysis(accessToken, { student_id: selected.id });
      setAnalyses((prev) => [created, ...(prev ?? [])]);
      setToast({ message: "Analysis generated.", type: "success" });
      setConfirmingGenerate(false);
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    } finally {
      setGenerating(false);
    }
  }

  async function openDetail(id: string) {
    try {
      const full = await getAiAnalysis(accessToken, id);
      setDetail(full);
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Could not load analysis.", type: "error" });
    }
  }

  const columns: AdminDataTableColumn<StudentAiAnalysisListItem>[] = [
    {
      key: "summary",
      header: "Summary",
      render: (a) => (
        <button className="text-left hover:text-helix" onClick={() => openDetail(a.id)}>
          {a.summary ? (a.summary.length > 100 ? `${a.summary.slice(0, 100)}…` : a.summary) : a.status === "failed" ? "Generation failed — click for details" : "—"}
        </button>
      ),
    },
    {
      key: "status",
      header: "Status",
      render: (a) => <Badge tone={a.status === "completed" ? "helix" : "signal"}>{a.status}</Badge>,
    },
    { key: "model", header: "Model", render: (a) => a.model_used ?? "—" },
    {
      key: "cost",
      header: "Cost",
      render: (a) => (a.estimated_cost_usd !== null ? `$${a.estimated_cost_usd.toFixed(5)}` : "—"),
    },
    { key: "created", header: "Generated", render: (a) => new Date(a.created_at).toLocaleString("en-US") },
  ];

  return (
    <div>
      <form onSubmit={handleSearch} className="flex gap-3">
        <Input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search by student name or email…"
          leftIcon={<SearchIcon size={16} />}
        />
        <Button type="submit" loading={searching}>
          Search
        </Button>
      </form>
      {searchError && <p className="mt-3 text-sm text-signal">{searchError}</p>}

      {students === null && !searching && (
        <p className="mt-6 text-sm text-ink-60">Search for a student to view or generate their AI analyses.</p>
      )}

      {students !== null && !selected && (
        <div className="mt-6 space-y-2">
          {students.map((s) => (
            <button
              key={s.id}
              onClick={() => openStudent(s)}
              className="block w-full rounded-md border border-ink-60/15 bg-paper-card px-4 py-3 text-left hover:border-helix"
            >
              <div className="font-medium text-ink">{s.full_name}</div>
              <div className="text-xs text-ink-60">{s.email}</div>
            </button>
          ))}
          {students.length === 0 && <p className="text-sm text-ink-60">No students found.</p>}
        </div>
      )}

      {selected && (
        <div className="mt-6">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <button className="text-xs text-helix hover:underline" onClick={() => setSelected(null)}>
                ← Back to search
              </button>
              <h2 className="mt-1 font-medium text-ink">{selected.full_name}</h2>
            </div>
            <Button onClick={() => setConfirmingGenerate(true)} leftIcon={<BrainIcon size={16} />}>
              Generate Analysis
            </Button>
          </div>

          <AdminDataTable
            columns={columns}
            rows={analyses ?? []}
            rowKey={(a) => a.id}
            loading={loadingAnalyses}
            emptyTitle="No analyses yet"
            emptyDescription="Generate the first AI analysis for this student."
            emptyIcon={<BrainIcon size={24} />}
          />
        </div>
      )}

      <ConfirmDialog
        isOpen={confirmingGenerate}
        onClose={() => setConfirmingGenerate(false)}
        onConfirm={confirmGenerate}
        title="Generate a new AI analysis?"
        description="This makes a real Gemini API call and incurs a real, small cost. It never overwrites a prior analysis — this adds a new one."
        confirmLabel="Generate"
        loading={generating}
      />

      <Dialog
        isOpen={detail !== null}
        onClose={() => setDetail(null)}
        title={detail?.status === "completed" ? "Analysis" : "Generation failed"}
        size="xl"
      >
        {detail && detail.status === "failed" && (
          <p className="text-sm text-signal">{detail.error_message}</p>
        )}
        {detail && detail.status === "completed" && (
          <div className="space-y-4 text-sm">
            <p className="text-ink">{detail.summary}</p>
            <div>
              <h4 className="font-medium text-ink">Strengths</h4>
              <ul className="mt-1 list-disc pl-5 text-ink-60">
                {detail.strengths?.map((s, i) => <li key={i}>{s}</li>)}
              </ul>
            </div>
            <div>
              <h4 className="font-medium text-ink">Weaknesses</h4>
              <ul className="mt-1 list-disc pl-5 text-ink-60">
                {detail.weaknesses?.map((s, i) => <li key={i}>{s}</li>)}
              </ul>
            </div>
            <div>
              <h4 className="font-medium text-ink">Recommended actions</h4>
              <ul className="mt-1 list-disc pl-5 text-ink-60">
                {detail.recommended_actions?.map((s, i) => <li key={i}>{s}</li>)}
              </ul>
            </div>
            <div className="grid grid-cols-2 gap-3 border-t border-ink-60/10 pt-3 text-xs text-ink-60">
              <div>Model: {detail.model_used}</div>
              <div>Cost: ${detail.estimated_cost_usd?.toFixed(5)}</div>
              <div>Tokens: {detail.input_tokens} in / {detail.output_tokens} out</div>
              <div>Response time: {detail.response_time_ms}ms</div>
            </div>
            <details className="text-xs">
              <summary className="cursor-pointer text-helix">Prompt sent</summary>
              <pre className="mt-2 max-h-64 overflow-auto whitespace-pre-wrap rounded bg-paper-muted p-3 text-ink-60">
                {detail.prompt_snapshot}
              </pre>
            </details>
            <details className="text-xs">
              <summary className="cursor-pointer text-helix">Raw response</summary>
              <pre className="mt-2 max-h-64 overflow-auto whitespace-pre-wrap rounded bg-paper-muted p-3 text-ink-60">
                {detail.raw_response_snapshot}
              </pre>
            </details>
          </div>
        )}
      </Dialog>

      {toast && <Toast message={toast.message} type={toast.type} isOpen onClose={() => setToast(null)} />}
    </div>
  );
}
