import Link from "next/link";
import { redirect } from "next/navigation";
import { requireStudent } from "@/lib/require-student";
import { ApiError, getAttemptReport, getTest } from "@/lib/api";
import StudentHeader from "@/components/student/StudentHeader";
import PageContainer from "@/components/student/PageContainer";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/Card";
import Button from "@/components/Button";
import Badge from "@/components/Badge";
import Progress from "@/components/Progress";
import DownloadReportButton from "@/components/student/DownloadReportButton";
import { formatDuration } from "@/lib/formatDuration";
import type { AttemptReportResponse } from "@conceptdna/shared-types";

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

  // Phase 8: the persisted per-attempt report is the single source of
  // truth here — every number on this page comes from what
  // finalize_attempt generated and stored at submit time, never
  // recomputed in the browser. A missing report (404) only happens for an
  // attempt submitted before Phase 8 existed — send those back rather
  // than rendering a half-populated page.
  let report: AttemptReportResponse;
  try {
    report = await getAttemptReport(accessToken, test.latest_attempt_id);
  } catch (err) {
    if (err instanceof ApiError && err.code === "report_not_available") {
      redirect(`/student/tests/${id}`);
    }
    throw err;
  }

  const markingScheme = (test.config.marking_scheme as { correct?: number; wrong?: number } | undefined) ?? {};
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
            <DownloadReportButton accessToken={accessToken} attemptId={test.latest_attempt_id} />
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
              {report.score}
              <span className="text-lg text-ink-60 font-normal"> / {report.max_possible_score}</span>
            </div>
            <p className="mt-1 text-xs text-ink-60 font-mono">
              NEET Scheme (+{markingScheme.correct ?? 4} / {markingScheme.wrong ?? -1})
            </p>
          </div>
          <div className="mt-4 pt-3 border-t border-ink-60/10">
            <Badge tone={report.score > 0 ? "helix" : "neutral"}>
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
                {report.accuracy_percentage}%
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <Progress value={report.accuracy_percentage} tone="helix" />
              <div className="flex justify-between text-xs text-ink-60 font-mono pt-1">
                <span>Time Taken</span>
                <span className="text-ink font-semibold">{formatDuration(report.time_taken_seconds)}</span>
              </div>
            </CardContent>
          </div>
          <div className="text-[11px] text-ink-60 pt-2 border-t border-ink-60/10">
            {report.correct_count + report.wrong_count} of {report.total_questions} questions attempted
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
              <span className="text-xs text-helix font-semibold">Correct (+{markingScheme.correct ?? 4})</span>
              <span className="font-bold text-helix">{report.correct_count}</span>
            </div>
            <div className="flex items-center justify-between p-2 rounded bg-signal/10 border border-signal/20">
              <span className="text-xs text-signal font-semibold">Incorrect ({markingScheme.wrong ?? -1})</span>
              <span className="font-bold text-signal">{report.wrong_count}</span>
            </div>
            <div className="flex items-center justify-between p-2 rounded bg-paper border border-ink-60/20">
              <span className="text-xs text-ink-60">Unattempted (0)</span>
              <span className="font-semibold text-ink-60">{report.unattempted_count}</span>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Subject-wise / Difficulty-wise Performance */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-8">
        <Card className="p-6">
          <h3 className="font-serif text-sm font-semibold text-ink mb-4">Subject-wise Performance</h3>
          <div className="space-y-3">
            {report.subject_breakdown.map((s) => (
              <div key={s.subject}>
                <div className="flex items-center justify-between text-xs mb-1">
                  <span className="text-ink font-medium">{s.subject}</span>
                  <span className="text-ink-60 font-mono">
                    {s.correct}/{s.total} · {s.accuracy_percentage !== null ? `${s.accuracy_percentage}%` : "—"}
                  </span>
                </div>
                <Progress value={s.accuracy_percentage ?? 0} tone="helix" size="sm" showValue={false} />
              </div>
            ))}
          </div>
        </Card>

        <Card className="p-6">
          <h3 className="font-serif text-sm font-semibold text-ink mb-4">Difficulty-wise Performance</h3>
          <div className="space-y-3">
            {report.difficulty_breakdown.map((d) => (
              <div key={d.difficulty}>
                <div className="flex items-center justify-between text-xs mb-1">
                  <span className="text-ink font-medium capitalize">{d.difficulty}</span>
                  <span className="text-ink-60 font-mono">
                    {d.correct}/{d.total} · {d.accuracy_percentage !== null ? `${d.accuracy_percentage}%` : "—"}
                  </span>
                </div>
                <Progress value={d.accuracy_percentage ?? 0} tone="rank" size="sm" showValue={false} />
              </div>
            ))}
          </div>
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
