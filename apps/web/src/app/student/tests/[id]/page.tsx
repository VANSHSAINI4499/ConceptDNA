import { redirect } from "next/navigation";
import { requireStudent } from "@/lib/require-student";
import { getAttempt, getBookmarks, getTest, startAttempt } from "@/lib/api";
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

  // Load existing answers for resume-after-refresh, and the current
  // server-computed remaining time (Phase 7 per Phase-Prompts.md) — this is
  // why this fetch isn't skippable even though `attempt` already has its
  // own remaining_seconds from startAttempt(): a resumed/refreshed session
  // needs the *current* value, not the one from when the attempt first
  // started, and getAttempt recomputes it fresh on every call
  // (app/tests/service.py's attempt_remaining_seconds).
  let initialAnswers: Record<string, string | null> = {};
  let initialRemainingSeconds: number | null = attempt.remaining_seconds;
  try {
    const attemptDetail = await getAttempt(accessToken, attempt.id);
    if (attemptDetail && attemptDetail.answers) {
      initialAnswers = attemptDetail.answers.reduce<Record<string, string | null>>((acc, a) => {
        acc[a.question_id] = a.selected_option_id;
        return acc;
      }, {});
    }
    initialRemainingSeconds = attemptDetail.remaining_seconds;
  } catch {
    // If fetching attempt details fails, start with empty answer map and
    // fall back to the remaining_seconds already returned by startAttempt above.
    initialAnswers = {};
  }

  // Real bookmark state (phases_of_question.md Phase 3) — fetched once
  // here rather than assumed empty; a failure here shouldn't block taking
  // the test, so the bookmark button just starts unbookmarked (the
  // student's own next click still round-trips through the real API).
  let bookmarkedQuestionIds: string[] = [];
  try {
    const bookmarks = await getBookmarks(accessToken);
    bookmarkedQuestionIds = bookmarks.items.map((b) => b.question_id);
  } catch {
    bookmarkedQuestionIds = [];
  }

  return (
    <TestPlayer
      accessToken={accessToken}
      test={test}
      attemptId={attempt.id}
      initialAnswers={initialAnswers}
      initialRemainingSeconds={initialRemainingSeconds}
      bookmarkedQuestionIds={bookmarkedQuestionIds}
    />
  );
}
