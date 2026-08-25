import { redirect } from "next/navigation";
import type { DemoAttemptResponse } from "@conceptdna/shared-types";
import { getDemoAttempt } from "@/lib/api";
import DemoResultView from "./DemoResultView";

// Public, unauthenticated (matches /demo itself) — the name + result shown
// here come from demo_attempts, fetched fresh on every load, so refreshing
// this page never loses the name or the score (Phase 2 requirement).
export const metadata = {
  title: "Your Demo Test Result — ConceptDNA",
};

export default async function DemoResultPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;

  let attempt: DemoAttemptResponse;
  try {
    attempt = await getDemoAttempt(id);
  } catch {
    redirect("/demo");
  }

  if (
    attempt.status !== "submitted" ||
    attempt.score === null ||
    attempt.total_questions === null ||
    attempt.correct_count === null ||
    attempt.wrong_count === null ||
    attempt.unattempted_count === null
  ) {
    redirect("/demo");
  }

  return (
    <DemoResultView
      name={attempt.name}
      score={attempt.score}
      accuracy={attempt.accuracy_percentage ?? 0}
      correct={attempt.correct_count}
      wrong={attempt.wrong_count}
      unattempted={attempt.unattempted_count}
      totalQuestions={attempt.total_questions}
      subjectBreakdown={attempt.subject_breakdown ?? []}
    />
  );
}
