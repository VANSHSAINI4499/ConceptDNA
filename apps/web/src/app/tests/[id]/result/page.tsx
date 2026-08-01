import { redirect } from "next/navigation";
import Link from "next/link";
import { requireStudent } from "@/lib/require-student";
import { getAttempt, getTest } from "@/lib/api";

export default async function TestResultPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const { accessToken } = await requireStudent();
  const test = await getTest(accessToken, id);

  if (test.status !== "submitted" || !test.latest_attempt_id) {
    redirect(`/tests/${id}`);
  }

  const attempt = await getAttempt(accessToken, test.latest_attempt_id);

  const correctCount = attempt.answers.filter((a) => a.is_correct === true).length;
  const wrongCount = attempt.answers.filter((a) => a.is_correct === false).length;
  const unattemptedCount = test.question_count - correctCount - wrongCount;
  const markingScheme = (test.config.marking_scheme as { correct?: number } | undefined) ?? {};
  const maxPossibleScore = test.question_count * (markingScheme.correct ?? 4);

  return (
    <main className="mx-auto w-full max-w-lg flex-1 px-4 py-12">
      <h1 className="font-serif text-xl">Result</h1>
      <p className="mt-1 text-sm text-ink-60 capitalize">{test.test_type} test</p>

      <div className="mt-8 rounded border border-ink-60/20 p-6 text-center">
        <div className="font-mono text-4xl tabular-nums">
          {attempt.score} <span className="text-lg text-ink-60">/ {maxPossibleScore}</span>
        </div>
        <p className="mt-1 text-sm text-ink-60">Raw score</p>
      </div>

      <dl className="mt-6 space-y-2 text-sm">
        <div className="flex justify-between">
          <span>Correct</span>
          <span className="font-mono">{correctCount}</span>
        </div>
        <div className="flex justify-between">
          <span>Wrong</span>
          <span className="font-mono">{wrongCount}</span>
        </div>
        <div className="flex justify-between">
          <span>Unattempted</span>
          <span className="font-mono">{unattemptedCount}</span>
        </div>
        <div className="flex justify-between border-t border-ink-60/20 pt-2">
          <span>Total questions</span>
          <span className="font-mono">{test.question_count}</span>
        </div>
      </dl>

      <Link href="/tests/new" className="mt-8 inline-block text-sm text-helix underline">
        Start another test →
      </Link>
    </main>
  );
}
