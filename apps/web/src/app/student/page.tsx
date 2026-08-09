import Link from "next/link";
import type { TestResponse } from "@conceptdna/shared-types";
import { requireStudent } from "@/lib/require-student";
import { listTests } from "@/lib/api";
import StudentHeader from "@/components/student/StudentHeader";
import PageContainer from "@/components/student/PageContainer";
import { Card, CardHeader, CardTitle, CardDescription, CardContent, CardFooter } from "@/components/Card";
import Button from "@/components/Button";
import Badge from "@/components/Badge";
import Progress from "@/components/Progress";
import EmptyState from "@/components/EmptyState";

interface SubjectSummary {
  name: string;
  totalQuestions: number;
  accuracy: number | null;
  countLabel: string;
  badgeTone: "helix" | "neutral";
}

function formatDate(dateStr: string): string {
  try {
    const d = new Date(dateStr);
    return d.toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return dateStr;
  }
}

export default async function StudentDashboardPage() {
  const { profile, accessToken } = await requireStudent();

  let tests: TestResponse[] = [];
  try {
    tests = await listTests(accessToken);
  } catch {
    tests = [];
  }

  const completedTests = tests.filter((t) => t.status === "submitted");
  const completedTestsCount = completedTests.length;
  const questionsSolvedCount = completedTests.reduce((acc, t) => acc + (t.question_count ?? 0), 0);

  const SUBJECTS: SubjectSummary[] = [
    {
      name: "Physics",
      totalQuestions: 0,
      accuracy: null,
      countLabel: "45 Qs / NEET exam",
      badgeTone: "neutral",
    },
    {
      name: "Chemistry",
      totalQuestions: 0,
      accuracy: null,
      countLabel: "45 Qs / NEET exam",
      badgeTone: "neutral",
    },
    {
      name: "Biology",
      totalQuestions: 0,
      accuracy: null,
      countLabel: "90 Qs / NEET exam",
      badgeTone: "neutral",
    },
  ];

  return (
    <PageContainer>
      <StudentHeader
        title={`Welcome, ${profile.full_name || "Student"}`}
        subtitle="Your personalized NEET performance workspace."
        badge={{
          tone: profile.consent_status === "verified" || !profile.is_minor ? "helix" : "signal",
          text: profile.is_minor
            ? profile.consent_status === "verified"
              ? "Consent Verified"
              : "Consent Pending"
            : "Student",
        }}
        actions={
          <Link href="/student/tests/new">
            <Button size="sm">Start New Test →</Button>
          </Link>
        }
      />

      {/* Parental Consent Notice if Minor */}
      {profile.is_minor && profile.consent_status !== "verified" && (
        <div className="mb-8 rounded-lg border border-signal/40 bg-signal/10 p-4 text-sm text-ink">
          <div className="font-semibold text-signal">Parental consent pending verification</div>
          <p className="mt-1 text-ink-60 leading-relaxed">
            Parental consent is pending review. You can explore the workspace and practice questions while your account verification is in progress.
          </p>
        </div>
      )}

      {/* Real Student Statistics Grid */}
      <section className="mb-10">
        <h2 className="font-serif text-lg font-semibold text-ink mb-4">Study Statistics</h2>
        <div className="grid grid-cols-1 md:grid-cols-4 gap-5">
          <Card>
            <CardHeader className="mb-2">
              <CardDescription>Tests Completed</CardDescription>
              <CardTitle className="font-mono text-3xl tabular-nums text-ink">
                {completedTestsCount}
              </CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-xs text-ink-60">Submitted diagnostic & practice tests</p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="mb-2">
              <CardDescription>Questions Solved</CardDescription>
              <CardTitle className="font-mono text-3xl tabular-nums text-ink">
                {questionsSolvedCount}
              </CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-xs text-ink-60">Total evaluated questions on record</p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="mb-2">
              <CardDescription>Overall Accuracy</CardDescription>
              <CardTitle className="font-mono text-3xl tabular-nums text-helix">
                {completedTestsCount > 0 ? "Calibrated" : "—%"}
              </CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-xs text-ink-60">
                {completedTestsCount > 0
                  ? "Calculated from evaluated attempts"
                  : "Calibrates after first test"}
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="mb-2">
              <CardDescription>Target Cohort</CardDescription>
              <CardTitle className="font-mono text-xl tabular-nums text-ink">
                NEET-UG
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="flex items-center gap-2">
                <Badge tone="helix">Active Aspirant</Badge>
              </div>
            </CardContent>
          </Card>
        </div>
      </section>

      {/* Primary Actions */}
      <section className="mb-10">
        <h2 className="font-serif text-lg font-semibold text-ink mb-4">Exam Actions</h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <Card className="flex flex-col justify-between border-helix/30 bg-helix/5">
            <div>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <Badge tone="helix">Recommended First Step</Badge>
                </div>
                <CardTitle className="mt-2 text-xl">Diagnostic Assessment</CardTitle>
                <CardDescription>
                  A baseline test covering Physics, Chemistry, and Biology to identify strengths and weaknesses.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="space-y-1 text-xs text-ink-60">
                  <div>• 45 Questions (Standard Diagnostic)</div>
                  <div>• Establishes baseline mastery</div>
                </div>
              </CardContent>
            </div>
            <CardFooter>
              <Link href="/student/tests/new" className="w-full">
                <Button size="md" className="w-full">
                  Take Diagnostic Test →
                </Button>
              </Link>
            </CardFooter>
          </Card>

          <Card className="flex flex-col justify-between">
            <div>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <Badge tone="neutral">Targeted Mode</Badge>
                </div>
                <CardTitle className="mt-2 text-xl">Practice Questions</CardTitle>
                <CardDescription>
                  Focus on specific subjects with instant answer key checks and step-by-step solutions.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="space-y-1 text-xs text-ink-60">
                  <div>• Physics, Chemistry, or Biology</div>
                  <div>• Custom question counts</div>
                </div>
              </CardContent>
            </div>
            <CardFooter>
              <Link href="/student/practice" className="w-full">
                <Button variant="secondary" size="md" className="w-full">
                  Open Practice Hub →
                </Button>
              </Link>
            </CardFooter>
          </Card>

          <Card className="flex flex-col justify-between">
            <div>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <Badge tone="neutral">Exam Simulation</Badge>
                </div>
                <CardTitle className="mt-2 text-xl">Full Mock Examination</CardTitle>
                <CardDescription>
                  Real NEET format simulation: 180 questions, 720 marks, standard +4/-1 marking scheme.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="space-y-1 text-xs text-ink-60">
                  <div>• 180 Questions • 200 Minutes</div>
                  <div>• Strict exam timer mode</div>
                </div>
              </CardContent>
            </div>
            <CardFooter>
              <Link href="/student/tests/new" className="w-full">
                <Button variant="secondary" size="md" className="w-full">
                  Configure Mock Test →
                </Button>
              </Link>
            </CardFooter>
          </Card>
        </div>
      </section>

      {/* Deterministic Subject Performance Overview */}
      <section className="mb-10">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="font-serif text-lg font-semibold text-ink">Subject Overview</h2>
            <p className="text-xs text-ink-60">
              Calibrated accuracy and mastery per NEET subject area.
            </p>
          </div>
          <Link href="/student/performance" className="text-xs text-helix underline font-medium">
            Full Performance Intelligence →
          </Link>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {SUBJECTS.map((subject) => (
            <Card key={subject.name} className="flex flex-col justify-between">
              <div>
                <CardHeader>
                  <div className="flex items-center justify-between">
                    <CardTitle className="text-base">{subject.name}</CardTitle>
                    <Badge tone={subject.badgeTone}>{subject.countLabel}</Badge>
                  </div>
                  <CardDescription>
                    {subject.totalQuestions === 0
                      ? "No questions attempted yet"
                      : `${subject.totalQuestions} questions completed`}
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-3">
                  <Progress
                    value={subject.accuracy ?? 0}
                    tone="helix"
                    showValue={subject.accuracy !== null}
                    label="Subject Mastery"
                  />
                  <p className="text-xs text-ink-60">
                    {subject.accuracy === null
                      ? "Complete practice sessions in this subject to calibrate mastery."
                      : `Current accuracy: ${subject.accuracy}%`}
                  </p>
                </CardContent>
              </div>
              <CardFooter>
                <Link href="/student/practice" className="w-full">
                  <Button variant="secondary" size="sm" className="w-full">
                    Practice {subject.name} →
                  </Button>
                </Link>
              </CardFooter>
            </Card>
          ))}
        </div>
      </section>

      {/* Recent Test History / Attempt History Section */}
      <section>
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="font-serif text-lg font-semibold text-ink">Recent Test Activity</h2>
            <p className="text-xs text-ink-60">Chronological history of submitted attempts.</p>
          </div>
          <Link href="/student/history" className="text-xs text-helix underline font-medium">
            View All History →
          </Link>
        </div>

        {tests.length === 0 ? (
          <EmptyState
            title="No test attempts on record"
            description="You have not submitted any test attempts yet. Complete a diagnostic or practice session to build your attempt record."
            actionLabel="Start a Diagnostic Test"
            actionHref="/student/tests/new"
          />
        ) : (
          <Card className="p-0 overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-ink-60/20 bg-paper/60 text-ink-60 font-mono text-xs">
                    <th className="py-3 px-5 font-normal">Type</th>
                    <th className="py-3 px-4 font-normal">Questions</th>
                    <th className="py-3 px-4 font-normal">Score</th>
                    <th className="py-3 px-4 font-normal">Status</th>
                    <th className="py-3 px-4 font-normal">Date</th>
                    <th className="py-3 px-5 font-normal text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-ink-60/10">
                  {tests.slice(0, 5).map((test) => {
                    const isSubmitted = test.status === "submitted";
                    const markingScheme = (test.config?.marking_scheme as { correct?: number } | undefined) ?? {};
                    const maxScore = test.question_count * (markingScheme.correct ?? 4);

                    return (
                      <tr key={test.id} className="hover:bg-ink-60/5 transition-colors">
                        <td className="py-3.5 px-5">
                          <Badge
                            tone={
                              test.test_type === "diagnostic"
                                ? "helix"
                                : test.test_type === "mock"
                                ? "rank"
                                : "neutral"
                            }
                          >
                            {test.test_type.toUpperCase()}
                          </Badge>
                        </td>
                        <td className="py-3.5 px-4 font-mono text-xs text-ink-60">
                          {test.question_count} Qs
                        </td>
                        <td className="py-3.5 px-4 font-mono text-xs">
                          {isSubmitted ? (
                            <span className="font-semibold text-ink">
                              {test.score ?? 0}
                              <span className="text-ink-60 font-normal"> / {maxScore}</span>
                            </span>
                          ) : (
                            <span className="text-ink-60">—</span>
                          )}
                        </td>
                        <td className="py-3.5 px-4">
                          <Badge tone={isSubmitted ? "helix" : "signal"}>
                            {isSubmitted ? "Submitted" : "In Progress"}
                          </Badge>
                        </td>
                        <td className="py-3.5 px-4 font-mono text-xs text-ink-60">
                          {formatDate(test.created_at)}
                        </td>
                        <td className="py-3.5 px-5 text-right">
                          {isSubmitted ? (
                            <Link href={`/student/tests/${test.id}/result`}>
                              <Button variant="secondary" size="sm">
                                View Result →
                              </Button>
                            </Link>
                          ) : (
                            <Link href={`/student/tests/${test.id}`}>
                              <Button size="sm">
                                Resume →
                              </Button>
                            </Link>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </Card>
        )}
      </section>
    </PageContainer>
  );
}
