"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import type { PaginatedQuestions, TestTemplateResponse } from "@conceptdna/shared-types";
import {
  ApiError,
  createTestTemplate,
  listQuestions,
  publishTestTemplate,
  setTestTemplateQuestions,
} from "@/lib/api";
import { Card, CardHeader, CardTitle, CardDescription } from "@/components/Card";
import Button from "@/components/Button";
import Input from "@/components/Input";
import Select from "@/components/Select";
import Badge from "@/components/Badge";

const STANDARDS = [
  { value: "11th", label: "11th" },
  { value: "12th", label: "12th" },
  { value: "dropper", label: "Dropper" },
];
const TEST_TYPES = [
  { value: "diagnostic", label: "Diagnostic" },
  { value: "practice", label: "Practice" },
  { value: "mock", label: "Mock" },
];
const SUBJECTS = ["Physics", "Chemistry", "Botany", "Zoology"];

interface DetailsForm {
  name: string;
  test_type: string;
  standard: string;
  question_count: string;
  duration_minutes: string;
  correct: string;
  wrong: string;
}

export default function CreateTestClient({
  accessToken,
  existingTemplate,
}: {
  accessToken: string;
  existingTemplate: TestTemplateResponse | null;
}) {
  // Resuming a draft skips straight to question selection — its details
  // are already saved; re-picking questions is safe since
  // setTestTemplateQuestions replaces the whole set, never appends.
  const [step, setStep] = useState<1 | 2 | 3>(existingTemplate ? 2 : 1);
  const [templateId, setTemplateId] = useState<string | null>(existingTemplate?.id ?? null);
  const [details, setDetails] = useState<DetailsForm>(
    existingTemplate
      ? {
          name: existingTemplate.name, test_type: existingTemplate.test_type, standard: existingTemplate.standard,
          question_count: String(existingTemplate.config.question_count),
          duration_minutes: String(existingTemplate.config.duration_minutes),
          correct: String(existingTemplate.config.marking_scheme.correct),
          wrong: String(existingTemplate.config.marking_scheme.wrong),
        }
      : {
          name: "", test_type: "mock", standard: "12th", question_count: "180", duration_minutes: "200",
          correct: "4", wrong: "-1",
        },
  );
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Step 2 state
  const [subjectFilter, setSubjectFilter] = useState("");
  const [questions, setQuestions] = useState<PaginatedQuestions["items"]>([]);
  const [loadingQuestions, setLoadingQuestions] = useState(false);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [publishedName, setPublishedName] = useState<string | null>(null);

  useEffect(() => {
    if (step !== 2) return;
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setLoadingQuestions(true);
    listQuestions(accessToken, {
      status: "approved", standard: details.standard, subject: subjectFilter || undefined, page_size: 100,
    })
      .then((res) => setQuestions(res.items))
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load questions."))
      .finally(() => setLoadingQuestions(false));
  }, [step, subjectFilter, accessToken, details.standard]);

  async function handleCreateDetails() {
    setSaving(true);
    setError(null);
    try {
      const created = await createTestTemplate(accessToken, {
        name: details.name,
        test_type: details.test_type as "diagnostic" | "practice" | "mock",
        standard: details.standard as "11th" | "12th" | "dropper",
        config: {
          question_count: Number(details.question_count),
          duration_minutes: Number(details.duration_minutes),
          marking_scheme: { correct: Number(details.correct), wrong: Number(details.wrong), unattempted: 0 },
        },
      });
      setTemplateId(created.id);
      setStep(2);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create test.");
    } finally {
      setSaving(false);
    }
  }

  function toggleQuestion(id: string) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  async function handleSaveQuestions() {
    if (!templateId) return;
    setSaving(true);
    setError(null);
    try {
      await setTestTemplateQuestions(accessToken, templateId, Array.from(selected));
      setStep(3);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save questions.");
    } finally {
      setSaving(false);
    }
  }

  async function handlePublish() {
    if (!templateId) return;
    setSaving(true);
    setError(null);
    try {
      const published = await publishTestTemplate(accessToken, templateId);
      setPublishedName(published.name);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not publish.");
    } finally {
      setSaving(false);
    }
  }

  const target = Number(details.question_count) || 0;

  if (publishedName) {
    return (
      <Card>
        <CardHeader>
          <CardTitle as="h3" className="text-base">
            Published
          </CardTitle>
        </CardHeader>
        <p className="text-sm text-ink-60">
          &quot;{publishedName}&quot; is published. Assign it to a batch or students from the Test Library.
        </p>
        <div className="mt-4 flex gap-3">
          <Link href="/admin/test-library">
            <Button>Go to Test Library</Button>
          </Link>
        </div>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-2 text-xs text-ink-60">
        <Badge tone={step >= 1 ? "helix" : "neutral"}>1. Details</Badge>
        <Badge tone={step >= 2 ? "helix" : "neutral"}>2. Questions</Badge>
        <Badge tone={step >= 3 ? "helix" : "neutral"}>3. Publish</Badge>
      </div>

      {error && <p className="text-sm text-signal">{error}</p>}

      {step === 1 && (
        <Card>
          <CardHeader>
            <CardTitle as="h3" className="text-base">
              Test Details
            </CardTitle>
          </CardHeader>
          <div className="space-y-4">
            <Input label="Test Name" value={details.name} onChange={(e) => setDetails({ ...details, name: e.target.value })} />
            <div className="grid grid-cols-2 gap-4">
              <Select
                label="Test Type"
                options={TEST_TYPES}
                value={details.test_type}
                onChange={(e) => setDetails({ ...details, test_type: e.target.value })}
              />
              <Select
                label="Standard"
                options={STANDARDS}
                value={details.standard}
                onChange={(e) => setDetails({ ...details, standard: e.target.value })}
              />
              <Input
                label="Question Count"
                type="number"
                value={details.question_count}
                onChange={(e) => setDetails({ ...details, question_count: e.target.value })}
              />
              <Input
                label="Duration (minutes)"
                type="number"
                value={details.duration_minutes}
                onChange={(e) => setDetails({ ...details, duration_minutes: e.target.value })}
              />
              <Input
                label="Marks per correct answer"
                type="number"
                value={details.correct}
                onChange={(e) => setDetails({ ...details, correct: e.target.value })}
              />
              <Input
                label="Marks per wrong answer"
                type="number"
                value={details.wrong}
                onChange={(e) => setDetails({ ...details, wrong: e.target.value })}
              />
            </div>
          </div>
          <div className="mt-6 flex justify-end">
            <Button onClick={handleCreateDetails} loading={saving} disabled={!details.name.trim()}>
              Next: Pick Questions →
            </Button>
          </div>
        </Card>
      )}

      {step === 2 && (
        <Card>
          <CardHeader>
            <CardTitle as="h3" className="text-base">
              Select Questions
            </CardTitle>
            <CardDescription>
              {selected.size} / {target} selected — approved, non-retired questions for {details.standard}.
            </CardDescription>
          </CardHeader>
          <select
            className="mb-4 rounded border border-ink-60/30 bg-paper px-2 py-1.5 text-sm text-ink outline-none focus:border-helix"
            value={subjectFilter}
            onChange={(e) => setSubjectFilter(e.target.value)}
          >
            <option value="">All subjects</option>
            {SUBJECTS.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
          {loadingQuestions ? (
            <p className="text-sm text-ink-60">Loading…</p>
          ) : (
            <div className="max-h-96 overflow-y-auto divide-y divide-ink-60/10 border border-ink-60/10 rounded">
              {questions.length === 0 && <p className="p-4 text-sm text-ink-60">No approved questions match.</p>}
              {questions.map((q) => (
                <label key={q.id} className="flex items-start gap-3 p-3 text-sm hover:bg-ink-60/5 cursor-pointer">
                  <input type="checkbox" checked={selected.has(q.id)} onChange={() => toggleQuestion(q.id)} className="mt-1" />
                  <div className="min-w-0">
                    <div className="text-ink-60 text-xs">
                      {q.subject} {q.chapter && `· ${q.chapter}`} · {q.difficulty}
                    </div>
                    <div className="text-ink truncate">Question #{q.question_number ?? q.id.slice(0, 8)}</div>
                  </div>
                </label>
              ))}
            </div>
          )}
          <div className="mt-6 flex justify-between">
            <Button variant="secondary" onClick={() => setStep(1)}>
              ← Back
            </Button>
            <Button onClick={handleSaveQuestions} loading={saving} disabled={selected.size === 0}>
              Next: Review →
            </Button>
          </div>
        </Card>
      )}

      {step === 3 && (
        <Card>
          <CardHeader>
            <CardTitle as="h3" className="text-base">
              Review &amp; Publish
            </CardTitle>
          </CardHeader>
          <dl className="space-y-2 text-sm mb-6">
            <div className="flex justify-between">
              <dt className="text-ink-60">Name</dt>
              <dd className="text-ink">{details.name}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-ink-60">Type / Standard</dt>
              <dd className="text-ink">
                {details.test_type} / {details.standard}
              </dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-ink-60">Questions selected</dt>
              <dd className="text-ink">
                {selected.size} (target {target})
              </dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-ink-60">Duration</dt>
              <dd className="text-ink">{details.duration_minutes} min</dd>
            </div>
          </dl>
          {selected.size < target && (
            <p className="mb-4 text-sm text-signal">
              You selected fewer questions ({selected.size}) than the configured count ({target}). Publishing may be
              rejected — go back and add more, or lower the question count.
            </p>
          )}
          <div className="flex justify-between">
            <Button variant="secondary" onClick={() => setStep(2)}>
              ← Back
            </Button>
            <Button onClick={handlePublish} loading={saving}>
              Publish Test →
            </Button>
          </div>
        </Card>
      )}
    </div>
  );
}
