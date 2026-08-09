import { redirect } from "next/navigation";
import { requireStudent } from "@/lib/require-student";
import { getAttempt, getTest, startAttempt } from "@/lib/api";
import TestPlayer from "./test-player";

export default async function StudentTestTakingPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const { accessToken } = await requireStudent();

  const test = await getTest(accessToken, id);

  if (test.status === "submitted") {
    redirect(`/student/tests/${id}/result`);
  }

  // Start or resume existing in-progress attempt
  const attempt = await startAttempt(accessToken, id);

  // Load existing answers for resume-after-refresh
  let initialAnswers: Record<string, string | null> = {};
  try {
    const attemptDetail = await getAttempt(accessToken, attempt.id);
    if (attemptDetail && attemptDetail.answers) {
      initialAnswers = attemptDetail.answers.reduce<Record<string, string | null>>((acc, a) => {
        acc[a.question_id] = a.selected_option_id;
        return acc;
      }, {});
    }
  } catch {
    // If fetching attempt details fails, start with empty answer map
    initialAnswers = {};
  }

  return (
    <TestPlayer
      accessToken={accessToken}
      test={test}
      attemptId={attempt.id}
      initialAnswers={initialAnswers}
      startedAt={attempt.started_at}
    />
  );
}
