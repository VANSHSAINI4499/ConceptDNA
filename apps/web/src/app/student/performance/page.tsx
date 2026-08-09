import Link from "next/link";
import { requireStudent } from "@/lib/require-student";
import { getStudentAnalytics } from "@/lib/api";
import StudentHeader from "@/components/student/StudentHeader";
import PageContainer from "@/components/student/PageContainer";
import { Card, CardHeader, CardTitle, CardDescription, CardContent, CardFooter } from "@/components/Card";
import Progress from "@/components/Progress";
import Button from "@/components/Button";
import Badge from "@/components/Badge";
import EmptyState from "@/components/EmptyState";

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

const CANONICAL_SUBJECT_SYLLABUS: Record<string, string> = {
  Physics: "45 Qs / Exam",
  Chemistry: "45 Qs / Exam",
  Botany: "45 Qs / Exam",
  Zoology: "45 Qs / Exam",
};

export default async function PerformancePage() {
  const { profile, accessToken } = await requireStudent();

  let analytics;
  try {
    analytics = await getStudentAnalytics(accessToken);
  } catch {
    analytics = {
      overall: {
        tests_completed: 0,
        questions_attempted: 0,
        questions_correct: 0,
        accuracy_percentage: null,
        average_score: null,
        average_time_per_question_seconds: null,
      },
      subjects: [
        { subject: "Physics", questions_attempted: 0, questions_correct: 0, accuracy_percentage: null, average_time_seconds: null },
        { subject: "Chemistry", questions_attempted: 0, questions_correct: 0, accuracy_percentage: null, average_time_seconds: null },
        { subject: "Botany", questions_attempted: 0, questions_correct: 0, accuracy_percentage: null, average_time_seconds: null },
        { subject: "Zoology", questions_attempted: 0, questions_correct: 0, accuracy_percentage: null, average_time_seconds: null },
      ],
      difficulties: [
        { difficulty: "easy", questions_attempted: 0, questions_correct: 0, accuracy_percentage: null },
        { difficulty: "medium", questions_attempted: 0, questions_correct: 0, accuracy_percentage: null },
        { difficulty: "hard", questions_attempted: 0, questions_correct: 0, accuracy_percentage: null },
      ],
      topics: [],
      progression: [],
    };
  }

  const { overall, subjects, difficulties, topics, progression } = analytics;

  return (
    <PageContainer>
      <StudentHeader
        title="Performance Analytics"
        subtitle="Live subject mastery, accuracy rates, and pacing metrics from your evaluated attempts."
        badge={{
          tone: profile.consent_status === "verified" || !profile.is_minor ? "helix" : "signal",
          text: "Student Profile",
        }}
        actions={
          <div className="flex gap-2">
            <Link href="/student/practice">
              <Button variant="secondary" size="sm">Practice Questions</Button>
            </Link>
            <Link href="/student/tests/new">
              <Button size="sm">Start Assessment →</Button>
            </Link>
          </div>
        }
      />

      {/* 1. Overall Metrics Summary */}
      <section className="mb-10">
        <h2 className="font-serif text-lg font-semibold text-ink mb-4">Overall Performance</h2>
        <div className="grid grid-cols-1 md:grid-cols-4 gap-5">
          <Card>
            <CardHeader className="mb-2">
              <CardDescription>Tests Completed</CardDescription>
              <CardTitle className="font-mono text-3xl tabular-nums text-ink">
                {overall.tests_completed}
              </CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-xs text-ink-60">Submitted diagnostic & practice tests</p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="mb-2">
              <CardDescription>Questions Attempted</CardDescription>
              <CardTitle className="font-mono text-3xl tabular-nums text-ink">
                {overall.questions_attempted}
              </CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-xs text-ink-60">
                {overall.questions_correct} correct responses
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="mb-2">
              <CardDescription>Overall Accuracy</CardDescription>
              <CardTitle className="font-mono text-3xl tabular-nums text-helix">
                {overall.accuracy_percentage !== null ? `${overall.accuracy_percentage}%` : "—%"}
              </CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-xs text-ink-60">
                {overall.accuracy_percentage !== null
                  ? "Evaluated correct response rate"
                  : "Calibrates after first test"}
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="mb-2">
              <CardDescription>Average Pacing</CardDescription>
              <CardTitle className="font-mono text-3xl tabular-nums text-ink">
                {overall.average_time_per_question_seconds !== null
                  ? `${overall.average_time_per_question_seconds}s`
                  : "—s"}
                <span className="text-xs font-normal text-ink-60"> / Q</span>
              </CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-xs text-ink-60">Target: 60s per question for NEET</p>
            </CardContent>
          </Card>
        </div>
      </section>

      {/* 2. Subject Mastery Overview */}
      <section className="mb-10">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="font-serif text-lg font-semibold text-ink">Subject Mastery</h2>
            <p className="text-xs text-ink-60">
              Live accuracy and volume distribution across the 4 NEET subject domains.
            </p>
          </div>
          <Badge tone="neutral">4 Subjects</Badge>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
          {subjects.map((s) => {
            const syllabusLabel = CANONICAL_SUBJECT_SYLLABUS[s.subject] || "NEET Domain";

            return (
              <Card key={s.subject} className="flex flex-col justify-between">
                <div>
                  <CardHeader>
                    <div className="flex items-center justify-between">
                      <CardTitle className="text-base">{s.subject}</CardTitle>
                      <Badge tone="neutral">{syllabusLabel}</Badge>
                    </div>
                    <CardDescription>
                      {s.questions_attempted === 0
                        ? "No attempts recorded"
                        : `${s.questions_attempted} questions completed (${s.questions_correct} correct)`}
                    </CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    <Progress
                      value={s.accuracy_percentage ?? 0}
                      tone="helix"
                      showValue={s.accuracy_percentage !== null}
                      label="Accuracy"
                    />
                    <div className="flex justify-between items-center text-xs text-ink-60">
                      <span>
                        {s.accuracy_percentage === null
                          ? "Mastery calibration pending"
                          : `${s.accuracy_percentage}% accuracy`}
                      </span>
                      {s.average_time_seconds !== null && (
                        <span className="font-mono">⏱ {s.average_time_seconds}s/Q</span>
                      )}
                    </div>
                  </CardContent>
                </div>
                <CardFooter>
                  <Link href="/student/practice" className="w-full">
                    <Button variant="secondary" size="sm" className="w-full">
                      Practice {s.subject} →
                    </Button>
                  </Link>
                </CardFooter>
              </Card>
            );
          })}
        </div>
      </section>

      {/* 3. Difficulty-Wise Performance */}
      <section className="mb-10">
        <h2 className="font-serif text-lg font-semibold text-ink mb-4">Difficulty Distribution</h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
          {difficulties.map((d) => {
            const tierTitle =
              d.difficulty === "easy"
                ? "Easy (Foundation)"
                : d.difficulty === "medium"
                ? "Medium (Standard)"
                : "Hard (Challenger)";

            const tierBadge =
              d.difficulty === "easy" ? "Tier 1" : d.difficulty === "medium" ? "Tier 2" : "Tier 3";

            const tierDesc =
              d.difficulty === "easy"
                ? "Core concept recall and direct formulas"
                : d.difficulty === "medium"
                ? "Multi-step numerical and analytical reasoning"
                : "Complex synthesis, assertion-reason & edge cases";

            return (
              <Card key={d.difficulty}>
                <CardHeader>
                  <div className="flex items-center justify-between">
                    <CardTitle className="text-base">{tierTitle}</CardTitle>
                    <Badge tone={d.difficulty === "easy" ? "helix" : d.difficulty === "medium" ? "neutral" : "signal"}>
                      {tierBadge}
                    </Badge>
                  </div>
                  <CardDescription>{tierDesc}</CardDescription>
                </CardHeader>
                <CardContent className="space-y-2">
                  <div className="font-mono text-2xl text-ink font-semibold tabular-nums">
                    {d.accuracy_percentage !== null ? `${d.accuracy_percentage}%` : "—%"}
                  </div>
                  <p className="text-xs text-ink-60">
                    {d.questions_attempted} questions attempted ({d.questions_correct} correct)
                  </p>
                </CardContent>
              </Card>
            );
          })}
        </div>
      </section>

      {/* 4. Chapter & Topic Precision Breakdown */}
      {topics.length > 0 && (
        <section className="mb-10">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="font-serif text-lg font-semibold text-ink">Topic Precision</h2>
              <p className="text-xs text-ink-60">
                Chapter and topic level performance across completed sessions.
              </p>
            </div>
            <Badge tone="helix">{topics.length} Topics Evaluated</Badge>
          </div>

          <Card className="p-0 overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-ink-60/20 bg-paper/60 text-ink-60 font-mono text-xs">
                    <th className="py-3 px-5 font-normal">Subject</th>
                    <th className="py-3 px-4 font-normal">Chapter</th>
                    <th className="py-3 px-4 font-normal">Topic</th>
                    <th className="py-3 px-4 font-normal text-right">Attempted</th>
                    <th className="py-3 px-4 font-normal text-right">Correct</th>
                    <th className="py-3 px-5 font-normal text-right">Accuracy</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-ink-60/10">
                  {topics.map((t, idx) => (
                    <tr key={`${t.subject}-${t.chapter}-${t.topic}-${idx}`} className="hover:bg-ink-60/5 transition-colors">
                      <td className="py-3.5 px-5 font-medium text-ink text-xs">
                        {t.subject}
                      </td>
                      <td className="py-3.5 px-4 text-xs text-ink">
                        {t.chapter || "General"}
                      </td>
                      <td className="py-3.5 px-4 text-xs text-ink-60">
                        {t.topic || "All Concepts"}
                      </td>
                      <td className="py-3.5 px-4 font-mono text-xs text-right text-ink">
                        {t.questions_attempted}
                      </td>
                      <td className="py-3.5 px-4 font-mono text-xs text-right text-helix font-semibold">
                        {t.questions_correct}
                      </td>
                      <td className="py-3.5 px-5 font-mono text-xs text-right font-bold text-ink">
                        {t.accuracy_percentage !== null ? `${t.accuracy_percentage}%` : "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </section>
      )}

      {/* 5. Score Progression Timeline */}
      <section>
        <h2 className="font-serif text-lg font-semibold text-ink mb-4">Score Trend & Progression</h2>
        {progression.length === 0 ? (
          <EmptyState
            title="No score progression history on record"
            description="Complete your first Diagnostic Assessment or Practice Test to visualize your score progression and accuracy trend."
            actionLabel="Take Diagnostic Test"
            actionHref="/student/tests/new"
          />
        ) : (
          <Card className="p-0 overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-ink-60/20 bg-paper/60 text-ink-60 font-mono text-xs">
                    <th className="py-3 px-5 font-normal">Test Type</th>
                    <th className="py-3 px-4 font-normal">Date Submitted</th>
                    <th className="py-3 px-4 font-normal">Raw Score</th>
                    <th className="py-3 px-4 font-normal">Accuracy</th>
                    <th className="py-3 px-4 font-normal">Time Spent</th>
                    <th className="py-3 px-5 font-normal text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-ink-60/10">
                  {progression.map((p) => (
                    <tr key={p.attempt_id} className="hover:bg-ink-60/5 transition-colors">
                      <td className="py-3.5 px-5">
                        <Badge
                          tone={
                            p.test_type === "diagnostic"
                              ? "helix"
                              : p.test_type === "mock"
                              ? "rank"
                              : "neutral"
                          }
                        >
                          {p.test_type.toUpperCase()}
                        </Badge>
                      </td>
                      <td className="py-3.5 px-4 font-mono text-xs text-ink-60">
                        {formatDate(p.submitted_at)}
                      </td>
                      <td className="py-3.5 px-4 font-mono text-xs font-semibold text-ink">
                        {p.score}
                        <span className="text-ink-60 font-normal"> / {p.max_possible_score}</span>
                      </td>
                      <td className="py-3.5 px-4 font-mono text-xs text-helix font-semibold">
                        {p.accuracy_percentage !== null ? `${p.accuracy_percentage}%` : "—"}
                      </td>
                      <td className="py-3.5 px-4 font-mono text-xs text-ink-60">
                        {p.time_spent_seconds}s
                      </td>
                      <td className="py-3.5 px-5 text-right">
                        <Link href={`/student/tests/${p.test_id}/result`}>
                          <Button variant="secondary" size="sm">
                            Result →
                          </Button>
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        )}
      </section>
    </PageContainer>
  );
}
