"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import Image from "next/image";
import type { TestDetailResponse } from "@conceptdna/shared-types";
import { submitAnswer, submitAttempt } from "@/lib/api";
import QuestionContent from "@/components/content/QuestionContent";
import OptionContent from "@/components/content/OptionContent";

// Design.md: test-taking mode is maximally quiet — Paper background, no
// navigation chrome, no color beyond Ink text and a single Helix progress
// indicator. This page deliberately renders no shared header/nav (the root
// layout doesn't force one — every other page just opts in).
export default function TestTaking({
  accessToken,
  test,
  attemptId,
}: {
  accessToken: string;
  test: TestDetailResponse;
  attemptId: string;
}) {
  const router = useRouter();
  const questions = test.questions;
  const [index, setIndex] = useState(0);
  const [selected, setSelected] = useState<Record<string, string | null>>({});
  const [saving, setSaving] = useState(false);
  const [confirmingSubmit, setConfirmingSubmit] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Set in the effect below (Date.now() is impure — must not run during render).
  const questionStartedAt = useRef(0);

  const question = questions[index];
  const answeredCount = Object.values(selected).filter((v) => v != null).length;

  useEffect(() => {
    questionStartedAt.current = Date.now();
  }, [index]);

  async function persist(questionId: string, optionId: string | null, answeredAtMs: number) {
    const timeSpent = Math.round((answeredAtMs - questionStartedAt.current) / 1000);
    setSaving(true);
    setError(null);
    try {
      await submitAnswer(accessToken, attemptId, {
        question_id: questionId,
        selected_option_id: optionId,
        time_spent_seconds: timeSpent,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save that answer.");
    } finally {
      setSaving(false);
    }
  }

  function selectOption(optionId: string, answeredAtMs: number) {
    setSelected((prev) => ({ ...prev, [question.id]: optionId }));
    void persist(question.id, optionId, answeredAtMs);
  }

  function goTo(i: number) {
    if (i >= 0 && i < questions.length) setIndex(i);
  }

  async function handleSubmit() {
    setSubmitting(true);
    setError(null);
    try {
      await submitAttempt(accessToken, attemptId);
      router.push(`/tests/${test.id}/result`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not submit the test.");
      setSubmitting(false);
    }
  }

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-2xl flex-col bg-paper px-4 py-10 text-ink">
      <div className="flex items-center justify-between text-sm">
        <span className="font-mono">
          Question {index + 1} / {questions.length}
        </span>
        <span className="font-mono text-ink-60">{answeredCount} answered</span>
      </div>
      <div className="mt-2 h-1 w-full rounded bg-ink-60/15">
        <div
          className="h-1 rounded bg-helix transition-all"
          style={{ width: `${((index + 1) / questions.length) * 100}%` }}
        />
      </div>

      <div className="mt-10 flex-1">
        {question.image_url && (
          <div className="relative aspect-[3/4] w-full overflow-hidden rounded border border-ink-60/20">
            <Image src={question.image_url} alt="Question" fill className="object-contain" unoptimized />
          </div>
        )}

        {question.stem_text && (
          <QuestionContent text={question.stem_text} className="mt-4 block whitespace-pre-line text-sm" />
        )}

        <ul className="mt-4 space-y-2">
          {question.options.map((opt) => (
            <li key={opt.id}>
              <label className="flex cursor-pointer items-start gap-2 rounded border border-ink-60/20 px-3 py-2 text-sm hover:border-helix">
                <input
                  type="radio"
                  name={`q-${question.id}`}
                  checked={selected[question.id] === opt.id}
                  onChange={() => selectOption(opt.id, Date.now())}
                  className="mt-1"
                />
                <span>
                  {opt.label && <span className="mr-2 text-ink-60">{opt.label}</span>}
                  <OptionContent text={opt.content} className="inline" />
                </span>
              </label>
            </li>
          ))}
        </ul>
      </div>

      {error && <p className="mt-4 text-sm text-signal">{error}</p>}

      <div className="mt-8 flex items-center justify-between">
        <button
          onClick={() => goTo(index - 1)}
          disabled={index === 0}
          className="rounded border border-ink-60/40 px-3 py-1.5 text-sm disabled:cursor-not-allowed disabled:opacity-40"
        >
          Previous
        </button>

        {index < questions.length - 1 ? (
          <button onClick={() => goTo(index + 1)} className="rounded bg-helix px-3 py-1.5 text-sm text-paper">
            Next
          </button>
        ) : (
          <button
            onClick={() => setConfirmingSubmit(true)}
            className="rounded bg-helix px-3 py-1.5 text-sm text-paper"
          >
            Submit test
          </button>
        )}
      </div>

      <div className="mt-6 flex flex-wrap gap-1.5">
        {questions.map((q, i) => (
          <button
            key={q.id}
            onClick={() => goTo(i)}
            className={`h-7 w-7 rounded text-xs font-mono ${
              i === index
                ? "bg-helix text-paper"
                : selected[q.id]
                  ? "border border-helix/50 text-ink"
                  : "border border-ink-60/30 text-ink-60"
            }`}
          >
            {i + 1}
          </button>
        ))}
      </div>

      {saving && <p className="mt-2 text-right text-xs text-ink-60">saving…</p>}

      {confirmingSubmit && (
        <div className="fixed inset-0 flex items-center justify-center bg-ink/40 px-4">
          <div className="w-full max-w-sm rounded bg-paper p-5 text-sm">
            <p>
              You&apos;ve answered {answeredCount} of {questions.length} questions. Submit the test now?
            </p>
            <div className="mt-4 flex justify-end gap-3">
              <button
                onClick={() => setConfirmingSubmit(false)}
                className="rounded border border-ink-60/40 px-3 py-1.5"
              >
                Keep going
              </button>
              <button
                onClick={handleSubmit}
                disabled={submitting}
                className="rounded bg-helix px-3 py-1.5 text-paper disabled:opacity-50"
              >
                {submitting ? "Submitting…" : "Submit"}
              </button>
            </div>
          </div>
        </div>
      )}
    </main>
  );
}
