"use client";

import { useState } from "react";
import Link from "next/link";
import type { GeneratedOptionPreview } from "@conceptdna/shared-types";
import { ApiError, generateQuestionDraft, saveQuestionDraft } from "@/lib/api";
import { Card, CardHeader, CardTitle, CardDescription } from "@/components/Card";
import Button from "@/components/Button";
import Input from "@/components/Input";
import Select from "@/components/Select";
import { Checkbox } from "@/components/forms/FormControls";
import { Toast } from "@/components/feedback/FeedbackComponents";
import { SparklesIcon } from "@/components/Icons";

const STANDARDS = [
  { value: "11th", label: "11th" },
  { value: "12th", label: "12th" },
  { value: "dropper", label: "Dropper" },
];
const SUBJECTS = ["Physics", "Chemistry", "Botany", "Zoology"];
const DIFFICULTIES = [
  { value: "easy", label: "Easy" },
  { value: "medium", label: "Medium" },
  { value: "hard", label: "Hard" },
];

interface Params {
  standard: string;
  subject: string;
  chapter: string;
  topic: string;
  difficulty: string;
}

interface DraftState {
  stem_text: string;
  options: GeneratedOptionPreview[];
  explanation: string;
  model: string | null;
}

export default function AiQuestionStudioClient({ accessToken }: { accessToken: string }) {
  const [params, setParams] = useState<Params>({
    standard: "12th", subject: "Physics", chapter: "", topic: "", difficulty: "medium",
  });
  const [draft, setDraft] = useState<DraftState | null>(null);
  const [generating, setGenerating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savedQuestionId, setSavedQuestionId] = useState<string | null>(null);
  const [toast, setToast] = useState<{ message: string; type: "success" | "error" } | null>(null);

  async function handleGenerate() {
    if (!params.chapter.trim()) {
      setError("Enter a chapter before generating.");
      return;
    }
    setGenerating(true);
    setError(null);
    setSavedQuestionId(null);
    try {
      const result = await generateQuestionDraft(accessToken, {
        standard: params.standard as "11th" | "12th" | "dropper",
        subject: params.subject,
        chapter: params.chapter,
        difficulty: params.difficulty as "easy" | "medium" | "hard",
        topic: params.topic || undefined,
      });
      setDraft({ stem_text: result.stem_text, options: result.options, explanation: result.explanation, model: result.model });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Generation failed.");
    } finally {
      setGenerating(false);
    }
  }

  function updateOption(index: number, patch: Partial<GeneratedOptionPreview>) {
    if (!draft) return;
    setDraft({
      ...draft,
      options: draft.options.map((o, i) => (i === index ? { ...o, ...patch } : o)),
    });
  }

  function setCorrect(index: number) {
    if (!draft) return;
    setDraft({ ...draft, options: draft.options.map((o, i) => ({ ...o, is_correct: i === index })) });
  }

  async function handleSaveDraft() {
    if (!draft) return;
    setSaving(true);
    setError(null);
    try {
      const saved = await saveQuestionDraft(accessToken, {
        standard: params.standard as "11th" | "12th" | "dropper",
        subject: params.subject,
        chapter: params.chapter,
        difficulty: params.difficulty as "easy" | "medium" | "hard",
        topic: params.topic || undefined,
        stem_text: draft.stem_text,
        options: draft.options,
        explanation: draft.explanation,
        generated_by_model: draft.model,
      });
      setSavedQuestionId(saved.id);
      setToast({ message: "Draft saved.", type: "success" });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save draft.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle as="h3" className="text-base">
            Parameters
          </CardTitle>
          <CardDescription>What should the question be about?</CardDescription>
        </CardHeader>
        <div className="grid grid-cols-2 gap-4">
          <Select label="Standard" options={STANDARDS} value={params.standard} onChange={(e) => setParams({ ...params, standard: e.target.value })} />
          <Select
            label="Subject"
            options={SUBJECTS.map((s) => ({ value: s, label: s }))}
            value={params.subject}
            onChange={(e) => setParams({ ...params, subject: e.target.value })}
          />
          <Input label="Chapter" value={params.chapter} onChange={(e) => setParams({ ...params, chapter: e.target.value })} />
          <Input label="Topic (optional)" value={params.topic} onChange={(e) => setParams({ ...params, topic: e.target.value })} />
          <Select
            label="Difficulty"
            options={DIFFICULTIES}
            value={params.difficulty}
            onChange={(e) => setParams({ ...params, difficulty: e.target.value })}
          />
        </div>
        {error && <p className="mt-3 text-sm text-signal">{error}</p>}
        <div className="mt-4">
          <Button onClick={handleGenerate} loading={generating} leftIcon={<SparklesIcon size={14} />}>
            Generate
          </Button>
        </div>
      </Card>

      {draft && (
        <Card>
          <CardHeader>
            <CardTitle as="h3" className="text-base">
              Review &amp; Edit
            </CardTitle>
            <CardDescription>Generated by {draft.model}. Edit anything before saving.</CardDescription>
          </CardHeader>

          <label className="block mb-4">
            <span className="text-xs font-medium text-ink">Question</span>
            <textarea
              value={draft.stem_text}
              onChange={(e) => setDraft({ ...draft, stem_text: e.target.value })}
              rows={3}
              className="mt-1.5 w-full rounded-md border border-ink-60/20 bg-paper px-3 py-2.5 text-sm text-ink outline-none focus:border-helix"
            />
          </label>

          <div className="space-y-2 mb-4">
            {draft.options.map((opt, i) => (
              <div key={i} className="flex items-center gap-3">
                <Checkbox checked={opt.is_correct} onChange={() => setCorrect(i)} />
                <input
                  value={opt.content}
                  onChange={(e) => updateOption(i, { content: e.target.value })}
                  className="flex-1 rounded-md border border-ink-60/20 bg-paper px-3 py-2 text-sm text-ink outline-none focus:border-helix"
                />
                {opt.is_correct && <span className="text-xs text-helix font-medium shrink-0">Correct</span>}
              </div>
            ))}
          </div>

          <label className="block mb-4">
            <span className="text-xs font-medium text-ink">Explanation</span>
            <textarea
              value={draft.explanation}
              onChange={(e) => setDraft({ ...draft, explanation: e.target.value })}
              rows={3}
              className="mt-1.5 w-full rounded-md border border-ink-60/20 bg-paper px-3 py-2.5 text-sm text-ink outline-none focus:border-helix"
            />
          </label>

          {savedQuestionId ? (
            <div className="flex items-center gap-3">
              <Link href={`/admin/questions/${savedQuestionId}`}>
                <Button variant="secondary">Open in Review Queue →</Button>
              </Link>
              <Button variant="ghost" onClick={() => { setDraft(null); setSavedQuestionId(null); }}>
                Generate Another
              </Button>
            </div>
          ) : (
            <Button onClick={handleSaveDraft} loading={saving}>
              Save Draft
            </Button>
          )}
        </Card>
      )}

      {toast && <Toast message={toast.message} type={toast.type} isOpen onClose={() => setToast(null)} />}
    </div>
  );
}
