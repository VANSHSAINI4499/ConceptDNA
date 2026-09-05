"use client";

import { useState } from "react";
import type { StudentListItem, StudentRecommendationsResponse } from "@conceptdna/shared-types";
import { ApiError, createRecommendationPin, getStudentRecommendations, listStudents, unpinRecommendation } from "@/lib/api";
import Badge from "@/components/Badge";
import Button from "@/components/Button";
import Dialog from "@/components/Dialog";
import Input from "@/components/Input";
import { Toast } from "@/components/feedback/FeedbackComponents";
import { SearchIcon } from "@/components/Icons";

export default function RecommendationsClient({ accessToken }: { accessToken: string }) {
  const [query, setQuery] = useState("");
  const [students, setStudents] = useState<StudentListItem[] | null>(null);
  const [selected, setSelected] = useState<StudentListItem | null>(null);
  const [data, setData] = useState<StudentRecommendationsResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [pinTarget, setPinTarget] = useState<{ subject: string; topic: string } | null>(null);
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);
  const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);

  async function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!query.trim()) return;
    try {
      const res = await listStudents(accessToken, { search: query.trim(), page_size: 20 });
      setStudents(res.items);
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Could not search students.", type: "error" });
    }
  }

  async function openStudent(student: StudentListItem) {
    setSelected(student);
    setLoading(true);
    try {
      const res = await getStudentRecommendations(accessToken, student.id);
      setData(res);
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Could not load recommendations.", type: "error" });
    } finally {
      setLoading(false);
    }
  }

  async function confirmPin() {
    if (!selected || !pinTarget) return;
    setSaving(true);
    try {
      const pin = await createRecommendationPin(accessToken, selected.id, { ...pinTarget, note: note || null });
      setData((prev) => (prev ? { ...prev, pins: [pin, ...prev.pins] } : prev));
      setToast({ message: "Pinned.", type: "success" });
      setPinTarget(null);
      setNote("");
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    } finally {
      setSaving(false);
    }
  }

  async function handleUnpin(pinId: string) {
    try {
      await unpinRecommendation(accessToken, pinId);
      setData((prev) => (prev ? { ...prev, pins: prev.pins.filter((p) => p.id !== pinId) } : prev));
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Something went wrong.", type: "error" });
    }
  }

  return (
    <div>
      <form onSubmit={handleSearch} className="flex gap-3">
        <Input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search by student name or email…"
          leftIcon={<SearchIcon size={16} />}
        />
        <Button type="submit">Search</Button>
      </form>

      {students === null && !selected && (
        <p className="mt-6 text-sm text-ink-60">Search for a student to view their real recommendations.</p>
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
          <button className="mb-4 text-xs text-helix hover:underline" onClick={() => setSelected(null)}>
            ← Back to search
          </button>
          <h2 className="mb-4 font-medium text-ink">{selected.full_name}</h2>

          {loading && <p className="text-sm text-ink-60">Loading…</p>}

          {!loading && data && (
            <>
              <h3 className="mb-2 font-serif text-base text-ink">Recovery missions (live)</h3>
              {!data.has_data && (
                <p className="text-sm text-ink-60">No standard set for this student — the engine has nothing to compute yet.</p>
              )}
              {data.has_data && data.missions.length === 0 && (
                <p className="text-sm text-ink-60">No weak topics right now — nothing for the engine to recommend.</p>
              )}
              <div className="space-y-2">
                {data.missions.map((m, i) => (
                  <div key={i} className="rounded-md border border-ink-60/15 p-4 text-sm">
                    <div className="flex items-center justify-between">
                      <span className="font-medium text-ink">
                        {m.subject} — {m.topic}
                      </span>
                      <button
                        className="text-xs text-helix hover:underline"
                        onClick={() => setPinTarget({ subject: m.subject, topic: m.topic })}
                      >
                        Pin
                      </button>
                    </div>
                    <p className="mt-1 text-ink-60">{m.reason}</p>
                    <p className="mt-1 text-xs text-ink-60">
                      Accuracy {m.accuracy_mastery.toFixed(1)}% · suggested {m.suggested_count} questions
                    </p>
                  </div>
                ))}
              </div>

              <h3 className="mb-2 mt-6 font-serif text-base text-ink">Admin pins</h3>
              {data.pins.length === 0 && <p className="text-sm text-ink-60">No pins yet.</p>}
              <div className="space-y-2">
                {data.pins.map((p) => (
                  <div key={p.id} className="flex items-center justify-between rounded-md border border-ink-60/15 px-4 py-2 text-sm">
                    <div>
                      <Badge tone="rank">
                        {p.subject} — {p.topic}
                      </Badge>
                      {p.note && <span className="ml-2 text-ink-60">{p.note}</span>}
                      <div className="mt-1 text-xs text-ink-60">
                        Pinned by {p.pinned_by_name} · {new Date(p.created_at).toLocaleDateString("en-US")}
                      </div>
                    </div>
                    <button className="text-xs text-signal hover:underline" onClick={() => handleUnpin(p.id)}>
                      Unpin
                    </button>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      )}

      <Dialog
        isOpen={pinTarget !== null}
        onClose={() => setPinTarget(null)}
        title="Pin this recommendation"
        description={pinTarget ? `${pinTarget.subject} — ${pinTarget.topic}` : undefined}
        primaryAction={{ label: "Pin", onClick: confirmPin, loading: saving }}
        secondaryAction={{ label: "Cancel", onClick: () => setPinTarget(null), variant: "secondary" }}
      >
        <Input label="Note (optional)" value={note} onChange={(e) => setNote(e.target.value)} placeholder="Flagged for a mentor call" />
      </Dialog>

      {toast && <Toast message={toast.message} type={toast.type} isOpen onClose={() => setToast(null)} />}
    </div>
  );
}
