"use client";

import { useState } from "react";
import type {
  AdaptiveEngineConfigResponse,
  AdaptiveEngineValues,
  SimulateResponse,
  StudentListItem,
} from "@conceptdna/shared-types";
import { ApiError, listStudents, saveAdaptiveEngineConfig, simulateAdaptiveEngine } from "@/lib/api";
import Button from "@/components/Button";
import Input from "@/components/Input";
import Badge from "@/components/Badge";
import { Toast } from "@/components/feedback/FeedbackComponents";
import { SearchIcon } from "@/components/Icons";

function WeightGroup({
  label,
  weights,
  onChange,
}: {
  label: string;
  weights: Record<string, number>;
  onChange: (next: Record<string, number>) => void;
}) {
  const sum = Object.values(weights).reduce((a, b) => a + b, 0);
  return (
    <div className="rounded-md border border-ink-60/15 p-4">
      <div className="mb-3 flex items-center justify-between">
        <h4 className="text-sm font-medium text-ink">{label}</h4>
        <span className={`font-mono text-xs ${Math.abs(sum - 1) > 0.01 ? "text-signal" : "text-ink-60"}`}>
          sum: {sum.toFixed(2)}
        </span>
      </div>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        {Object.entries(weights).map(([key, value]) => (
          <Input
            key={key}
            label={key.replace(/_/g, " ")}
            type="number"
            step="0.01"
            value={value}
            onChange={(e) => onChange({ ...weights, [key]: Number(e.target.value) })}
          />
        ))}
      </div>
    </div>
  );
}

export default function AdaptiveEngineClient({
  accessToken,
  initialConfig,
  initialVersions,
}: {
  accessToken: string;
  initialConfig: AdaptiveEngineConfigResponse;
  initialVersions: AdaptiveEngineConfigResponse[];
}) {
  const [values, setValues] = useState<AdaptiveEngineValues>(initialConfig.values);
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [versions, setVersions] = useState(initialVersions);
  const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);

  const [studentQuery, setStudentQuery] = useState("");
  const [students, setStudents] = useState<StudentListItem[] | null>(null);
  const [selectedStudent, setSelectedStudent] = useState<StudentListItem | null>(null);
  const [subject, setSubject] = useState("Physics");
  const [count, setCount] = useState("20");
  const [simulateResult, setSimulateResult] = useState<SimulateResponse | null>(null);
  const [simulating, setSimulating] = useState(false);

  async function handleSave() {
    setSaving(true);
    setSaveError(null);
    try {
      const saved = await saveAdaptiveEngineConfig(accessToken, { values, notes: notes || null });
      setVersions((prev) => [saved, ...prev]);
      setNotes("");
      setToast({ message: `Saved as version ${saved.version} and made active.`, type: "success" });
    } catch (err) {
      setSaveError(err instanceof ApiError ? err.message : "Something went wrong.");
    } finally {
      setSaving(false);
    }
  }

  async function handleStudentSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!studentQuery.trim()) return;
    try {
      const res = await listStudents(accessToken, { search: studentQuery.trim(), page_size: 10 });
      setStudents(res.items);
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Could not search students.", type: "error" });
    }
  }

  async function handleSimulate() {
    if (!selectedStudent) return;
    setSimulating(true);
    try {
      const result = await simulateAdaptiveEngine(accessToken, {
        student_id: selectedStudent.id, subject, count: Number(count) || 20, values,
      });
      setSimulateResult(result);
    } catch (err) {
      setToast({ message: err instanceof ApiError ? err.message : "Simulation failed.", type: "error" });
    } finally {
      setSimulating(false);
    }
  }

  return (
    <div className="space-y-8">
      <section>
        <h3 className="mb-3 font-serif text-lg text-ink">Config — version {initialConfig.version}</h3>
        {saveError && <p className="mb-3 text-sm text-signal">{saveError}</p>}
        <div className="space-y-4">
          <div className="grid grid-cols-3 gap-3">
            <Input
              label="Recent attempts window"
              type="number"
              value={values.recent_attempts_window}
              onChange={(e) => setValues({ ...values, recent_attempts_window: Number(e.target.value) })}
            />
            <Input
              label="Min attempts (adaptive subject)"
              type="number"
              value={values.min_attempts_for_adaptive_subject}
              onChange={(e) => setValues({ ...values, min_attempts_for_adaptive_subject: Number(e.target.value) })}
            />
            <Input
              label="Min attempts (topic confidence)"
              type="number"
              value={values.min_attempts_for_topic_confidence}
              onChange={(e) => setValues({ ...values, min_attempts_for_topic_confidence: Number(e.target.value) })}
            />
          </div>

          <WeightGroup
            label="Adaptive pool weights"
            weights={values.adaptive_pool_weights}
            onChange={(w) => setValues({ ...values, adaptive_pool_weights: w as typeof values.adaptive_pool_weights })}
          />
          <WeightGroup
            label="Baseline pool weights"
            weights={values.baseline_pool_weights}
            onChange={(w) => setValues({ ...values, baseline_pool_weights: w as typeof values.baseline_pool_weights })}
          />
          <WeightGroup
            label="Weakness score weights"
            weights={values.weakness_score_weights}
            onChange={(w) => setValues({ ...values, weakness_score_weights: w as typeof values.weakness_score_weights })}
          />

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Input
              label="Max weak topics"
              type="number"
              value={values.max_weak_topics_per_set}
              onChange={(e) => setValues({ ...values, max_weak_topics_per_set: Number(e.target.value) })}
            />
            <Input
              label="Max mistake topics"
              type="number"
              value={values.max_recent_mistake_topics}
              onChange={(e) => setValues({ ...values, max_recent_mistake_topics: Number(e.target.value) })}
            />
            <Input
              label="Max exploration topics"
              type="number"
              value={values.max_exploration_topics}
              onChange={(e) => setValues({ ...values, max_exploration_topics: Number(e.target.value) })}
            />
            <Input
              label="Max maintenance topics"
              type="number"
              value={values.max_maintenance_topics}
              onChange={(e) => setValues({ ...values, max_maintenance_topics: Number(e.target.value) })}
            />
          </div>

          <Input label="Notes (why this change)" value={notes} onChange={(e) => setNotes(e.target.value)} />
          <Button onClick={handleSave} loading={saving}>
            Save as new version
          </Button>
        </div>
      </section>

      <section>
        <h3 className="mb-3 font-serif text-lg text-ink">Version history</h3>
        <div className="space-y-2">
          {versions.map((v) => (
            <div key={v.id} className="flex items-center justify-between rounded-md border border-ink-60/15 px-4 py-2 text-sm">
              <div>
                <span className="font-mono">v{v.version}</span>{" "}
                <span className="text-ink-60">{v.notes ?? "no notes"}</span>
              </div>
              <div className="flex items-center gap-3">
                <span className="text-xs text-ink-60">{new Date(v.created_at).toLocaleString("en-US")}</span>
                {v.is_active && <Badge tone="helix">Active</Badge>}
              </div>
            </div>
          ))}
        </div>
      </section>

      <section>
        <h3 className="mb-3 font-serif text-lg text-ink">Simulate</h3>
        <p className="mb-3 text-sm text-ink-60">
          Dry-run against a real student&apos;s real history using the values above (unsaved changes included) —
          draws real questions but creates no Test row.
        </p>
        <form onSubmit={handleStudentSearch} className="flex gap-3">
          <Input
            value={studentQuery}
            onChange={(e) => setStudentQuery(e.target.value)}
            placeholder="Search by student name or email…"
            leftIcon={<SearchIcon size={16} />}
          />
          <Button type="submit" variant="secondary">
            Search
          </Button>
        </form>
        {students && !selectedStudent && (
          <div className="mt-3 space-y-1">
            {students.map((s) => (
              <button
                key={s.id}
                onClick={() => setSelectedStudent(s)}
                className="block w-full rounded-md border border-ink-60/15 px-3 py-2 text-left text-sm hover:border-helix"
              >
                {s.full_name} — <span className="text-ink-60">{s.email}</span>
              </button>
            ))}
          </div>
        )}
        {selectedStudent && (
          <div className="mt-4 space-y-3">
            <p className="text-sm text-ink">
              Simulating for <strong>{selectedStudent.full_name}</strong>{" "}
              <button className="text-xs text-helix hover:underline" onClick={() => setSelectedStudent(null)}>
                (change)
              </button>
            </p>
            <div className="flex gap-3">
              <Input label="Subject" value={subject} onChange={(e) => setSubject(e.target.value)} />
              <Input label="Count" type="number" value={count} onChange={(e) => setCount(e.target.value)} />
              <div className="flex items-end">
                <Button onClick={handleSimulate} loading={simulating}>
                  Simulate
                </Button>
              </div>
            </div>
            {simulateResult && (
              <div className="rounded-md border border-ink-60/15 p-4 text-sm">
                <p>
                  Strategy: <Badge tone={simulateResult.strategy === "adaptive" ? "helix" : "neutral"}>{simulateResult.strategy}</Badge>{" "}
                  — {simulateResult.question_count} questions selected
                </p>
                <ul className="mt-2 space-y-1 text-ink-60">
                  {simulateResult.pools.map((p, i) => (
                    <li key={i}>
                      {p.pool}: {p.topic ?? "—"} × {p.count}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </section>

      {toast && <Toast message={toast.message} type={toast.type} isOpen onClose={() => setToast(null)} />}
    </div>
  );
}
