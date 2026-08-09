import Link from "next/link";
import { redirect } from "next/navigation";
import { requireStudent } from "@/lib/require-student";
import { getAttempt, getTest } from "@/lib/api";
import StudentHeader from "@/components/student/StudentHeader";
import PageContainer from "@/components/student/PageContainer";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/Card";
import Button from "@/components/Button";
import Badge from "@/components/Badge";
import Progress from "@/components/Progress";

function formatDuration(startedAt?: string | null, submittedAt?: string | null, sumSeconds?: number): string {
  let seconds = sumSeconds ?? 0;
  if (startedAt && submittedAt) {
    const diff = Math.floor((new Date(submittedAt).getTime() - new Date(startedAt).getTime()) / 1000);
    if (diff > 0) seconds = diff;
  }
  const hrs = Math.floor(seconds / 3600);
  const mins = Math.floor((seconds % 3600) / 60);
  const secs = seconds % 60;
  if (hrs > 0) return `${hrs}h ${mins}m ${secs}s`;
  if (mins > 0) return `${mins}m ${secs}s`;
  return `${secs}s`;
}

export default async function StudentTestResultPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const { accessToken } = await requireStudent();

  const test = await getTest(accessToken, id);

  if (test.status !== "submitted" || !test.latest_attempt_id) {
    redirect(`/student/tests/${id}`);
  }

  const attempt = await getAttempt(accessToken, test.latest_attempt_id);

  const correctCount = attempt.answers.filter((a) => a.is_correct === true).length;
  const wrongCount = attempt.answers.filter((a) => a.is_correct === false).length;
  const unattemptedCount = Math.max(0, test.question_count - correctCount - wrongCount);
  const attemptedCount = correctCount + wrongCount;

  const accuracy = attemptedCount > 0 ? Math.round((correctCount / attemptedCount) * 1000) / 10 : 0;

  const totalTimeSpentSeconds = attempt.answers.reduce(
    (acc, a) => acc + (a.time_spent_seconds ?? 0),
    0
  );
  const formattedTime = formatDuration(attempt.started_at, attempt.submitted_at, totalTimeSpentSeconds);

  const markingScheme = (test.config.marking_scheme as { correct?: number; wrong?: number } | undefined) ?? {};
  const maxPossibleScore = test.question_count * (markingScheme.correct ?? 4);

  const testSubject = (test.config.subject as string | undefined) ?? null;

  return (
    <PageContainer maxWidth="lg">
      <StudentHeader
        title="Test Performance Report"
        subtitle={`Session ID: ${id}`}
        badge={{
          tone: "helix",
          text: test.test_type.toUpperCase(),
        }}
        actions={
          <div className="flex items-center gap-3">
            <Link href="/student/practice">
              <Button variant="secondary" size="sm">Practice Again</Button>
            </Link>
            <Link href={`/student/tests/${id}/solutions`}>
              <Button size="sm">Inspect Solutions →</Button>
            </Link>
          </div>
        }
      />

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
        {/* Score Summary Box */}
        <Card className="text-center p-6 flex flex-col justify-between">
          <div>
            <span className="text-xs font-mono uppercase tracking-wider text-ink-60">
              Raw Score
            </span>
            <div className="mt-3 font-mono text-5xl font-bold tabular-nums text-ink">
              {attempt.score ?? 0}
              <span className="text-lg text-ink-60 font-normal"> / {maxPossibleScore}</span>
            </div>
            <p className="mt-1 text-xs text-ink-60 font-mono">
              NEET Scheme (+{markingScheme.correct ?? 4} / {markingScheme.wrong ?? -1})
            </p>
          </div>
          <div className="mt-4 pt-3 border-t border-ink-60/10">
            <Badge tone={attempt.score && attempt.score > 0 ? "helix" : "neutral"}>
              Status: Submitted & Evaluated
            </Badge>
          </div>
        </Card>

        {/* Accuracy & Speed Card */}
        <Card className="p-6 flex flex-col justify-between">
          <div>
            <CardHeader className="mb-2">
              <CardDescription>Accuracy & Time</CardDescription>
              <CardTitle className="font-mono text-3xl tabular-nums text-helix">
                {accuracy}%
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <Progress value={accuracy} tone="helix" />
              <div className="flex justify-between text-xs text-ink-60 font-mono pt-1">
                <span>Duration</span>
                <span className="text-ink font-semibold">{formattedTime}</span>
              </div>
            </CardContent>
          </div>
          <div className="text-[11px] text-ink-60 pt-2 border-t border-ink-60/10">
            {attemptedCount} of {test.question_count} questions attempted
          </div>
        </Card>

        {/* Breakdown Card */}
        <Card className="p-6 flex flex-col justify-between">
          <CardHeader className="mb-2">
            <CardDescription>Attempt Breakdown</CardDescription>
            <CardTitle className="text-base font-normal">
              {testSubject ? `Subject: ${testSubject}` : "Comprehensive Test"}
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm font-mono">
            <div className="flex items-center justify-between p-2 rounded bg-helix/10 border border-helix/20">
              <span className="text-xs text-helix font-semibold">Correct (+4)</span>
              <span className="font-bold text-helix">{correctCount}</span>
            </div>
            <div className="flex items-center justify-between p-2 rounded bg-signal/10 border border-signal/20">
              <span className="text-xs text-signal font-semibold">Incorrect (-1)</span>
              <span className="font-bold text-signal">{wrongCount}</span>
            </div>
            <div className="flex items-center justify-between p-2 rounded bg-paper border border-ink-60/20">
              <span className="text-xs text-ink-60">Unattempted (0)</span>
              <span className="font-semibold text-ink-60">{unattemptedCount}</span>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Next Steps Banner */}
      <Card className="p-6">
        <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
          <div>
            <h3 className="font-serif text-lg font-semibold text-ink">
              Review Question Solutions
            </h3>
            <p className="mt-1 text-sm text-ink-60">
              Inspect step-by-step verified explanations, review diagram crops, and analyze mistakes.
            </p>
          </div>
          <div className="flex items-center gap-3 shrink-0">
            <Link href="/student">
              <Button variant="secondary" size="md">Dashboard</Button>
            </Link>
            <Link href={`/student/tests/${id}/solutions`}>
              <Button size="md">Open Solutions Viewer →</Button>
            </Link>
          </div>
        </div>
      </Card>
    </PageContainer>
  );
}
