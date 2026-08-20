import React from "react";
import Link from "next/link";
import type {
  TestResponse,
  StudentAnalyticsResponse,
  LearningDnaResponse,
  AirPredictionResponse,
} from "@conceptdna/shared-types";
import type { ProfileResponse } from "@/shared/services";
import StudentHeader from "@/components/student/StudentHeader";
import PageContainer from "@/components/student/PageContainer";
import { Card, CardHeader, CardTitle, CardDescription, CardContent, CardFooter } from "@/components/Card";
import Button from "@/components/Button";
import Badge from "@/components/Badge";
import EmptyState from "@/components/EmptyState";
import StatCard from "@/components/StatCard";
import ChecklistCard from "@/components/ChecklistCard";
import MetricChart from "@/components/MetricChart";
import HelixProgress from "@/components/HelixProgress";
import { SparklesIcon, TrendingUpIcon, DnaIcon } from "@/components/Icons";

const SUBJECT_TONE: Record<string, string> = {
  Physics: "#3b82f6",
  Chemistry: "#ef4444",
  Botany: "#22c55e",
  Zoology: "#8b5cf6",
};

// NEET/AIR ranks are always discussed in lakhs in India, not thousands —
// "15L" reads naturally here, "1500K" doesn't.
function formatRank(n: number): string {
  if (n >= 100_000) return `${(n / 100_000).toFixed(1).replace(/\.0$/, "")}L`;
  if (n >= 1_000) return `${(n / 1_000).toFixed(1).replace(/\.0$/, "")}K`;
  return String(n);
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

export interface DashboardViewProps {
  profile: ProfileResponse;
  tests: TestResponse[];
  analytics: StudentAnalyticsResponse | null;
  learningDna: LearningDnaResponse | null;
  airPrediction: AirPredictionResponse | null;
}

export const DashboardView: React.FC<DashboardViewProps> = ({
  profile,
  tests,
  analytics,
  learningDna,
  airPrediction,
}) => {
  const overall = analytics?.overall ?? null;
  const subjects = analytics?.subjects.filter((s) => s.questions_attempted > 0) ?? [];
  const progression = analytics?.progression ?? [];
  const topics = analytics?.topics.filter((t) => t.questions_attempted >= 3) ?? [];

  // Top 3 topics by attempt count, across all subjects, for the dashboard's
  // compact preview — the full per-subject breakdown lives on
  // /student/learning-analysis.
  const topMasteryTopics = (learningDna?.subjects ?? [])
    .flatMap((s) => s.topics.map((t) => ({ ...t, subject: s.subject })))
    .sort((a, b) => b.questions_attempted - a.questions_attempted)
    .slice(0, 3);

  const completedTests = tests.filter((t) => t.status === "submitted");
  const completedTestsCount = completedTests.length;
  const inProgressTest = tests.find((t) => t.status === "in_progress") ?? null;
  const questionsSolvedCount = overall?.questions_attempted ?? 0;
  const accuracyPercentage = overall?.accuracy_percentage ?? null;
  const avgTimePerQuestion = overall?.average_time_per_question_seconds ?? null;

  // Weakest real subject/topic, used for the insight banner and Next Best
  // Step — derived from actually-attempted questions, not fabricated.
  const weakestSubject = subjects.length
    ? [...subjects].sort((a, b) => (a.accuracy_percentage ?? 100) - (b.accuracy_percentage ?? 100))[0]
    : null;
  const weakestTopic = topics.length
    ? [...topics].sort((a, b) => (a.accuracy_percentage ?? 100) - (b.accuracy_percentage ?? 100))[0]
    : null;

  return (
    <PageContainer>
      <StudentHeader
        title={`Good Morning, ${profile.full_name?.split(" ")[0] || "Student"}`}
        subtitle="Let's improve something today."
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

      {/* Insight banner */}
      <div className="mb-6 flex items-start gap-3 rounded-lg bg-helix/5 border border-helix/15 p-4">
        <SparklesIcon size={18} className="text-helix shrink-0 mt-0.5" />
        <p className="text-sm text-ink">
          {weakestSubject
            ? `Your weakest subject right now is ${weakestSubject.subject} at ${Math.round(
                weakestSubject.accuracy_percentage ?? 0
              )}% accuracy.`
            : "Take your first Diagnostic Test to unlock a personalized performance snapshot."}
        </p>
      </div>

      {/* Stat strip (6 cards) + Next Best Step */}
      <section className="mb-10 grid grid-cols-1 lg:grid-cols-[1fr_320px] gap-6">
        <div className="grid grid-cols-2 md:grid-cols-3 gap-5">
          <StatCard
            label="NEET Predicted Score"
            value={
              airPrediction?.has_data
                ? `${airPrediction.predicted_marks_low}–${airPrediction.predicted_marks_high}`
                : "—"
            }
            unit={airPrediction?.has_data ? "/ 720 (est.)" : undefined}
            tone="rank"
            preview={!airPrediction?.has_data}
          />
          <StatCard
            label="Predicted AIR"
            value={
              airPrediction?.has_data && airPrediction.predicted_rank_low && airPrediction.predicted_rank_high
                ? `${formatRank(airPrediction.predicted_rank_low)}–${formatRank(airPrediction.predicted_rank_high)}`
                : "—"
            }
            unit={airPrediction?.has_data ? "est. range" : undefined}
            tone="rank"
            preview={!airPrediction?.has_data}
          />
          <StatCard
            label="Overall Accuracy"
            value={accuracyPercentage !== null ? `${Math.round(accuracyPercentage)}%` : "—"}
            tone="helix"
          />
          <StatCard
            label="Avg Time / Question"
            value={avgTimePerQuestion !== null ? Math.round(avgTimePerQuestion) : "—"}
            unit={avgTimePerQuestion !== null ? "sec" : undefined}
            tone="helix"
          />
          <StatCard label="Tests Completed" value={completedTestsCount} tone="helix" />
          <StatCard label="Questions Attempted" value={questionsSolvedCount} tone="helix" />
        </div>

        <Card className="flex flex-col">
          <h4 className="font-serif text-sm font-semibold text-ink">Your Next Best Step</h4>
          {weakestTopic ? (
            <>
              <div className="mt-3 flex-1">
                <p className="text-sm font-medium text-ink">
                  {weakestTopic.subject}
                  {weakestTopic.topic ? ` — ${weakestTopic.topic}` : weakestTopic.chapter ? ` — ${weakestTopic.chapter}` : ""}
                </p>
                <p className="text-xs text-ink-60 mt-0.5">Recommended Practice</p>
                <p className="text-xs text-ink-60 mt-3 leading-relaxed">
                  {Math.round(weakestTopic.accuracy_percentage ?? 0)}% accuracy across {weakestTopic.questions_attempted}{" "}
                  attempted questions here — your lowest-scoring topic with enough attempts to be meaningful.
                </p>
              </div>
              <Link href="/student/recovery" className="mt-4">
                <Button size="sm" fullWidth>Practice Now →</Button>
              </Link>
            </>
          ) : (
            <div className="mt-3 flex-1">
              <p className="text-xs text-ink-60 leading-relaxed">
                Complete a few tests and this fills in with your actual lowest-scoring topic — not a guess.
              </p>
            </div>
          )}
        </Card>
      </section>

      {/* Trend / Subject Performance / Learning DNA */}
      <section className="mb-10 grid grid-cols-1 lg:grid-cols-3 gap-6">
        <MetricChart
          title="Your Preparation Trend"
          type="sparkline"
          data={progression
            .slice()
            .reverse()
            .slice(0, 6)
            .map((p, i) => ({ label: `T${i + 1}`, value: p.score }))}
        />
        <Card>
          <div className="flex items-center justify-between mb-4">
            <h4 className="font-serif text-sm font-semibold text-ink">Subject Performance</h4>
            <Link href="/student/performance" className="text-xs text-helix font-medium">View All</Link>
          </div>
          {subjects.length > 0 ? (
            <div className="space-y-4">
              {subjects.map((s) => {
                const accuracy = Math.round(s.accuracy_percentage ?? 0);
                const tone = SUBJECT_TONE[s.subject] ?? "#6b7280";
                return (
                  <div key={s.subject}>
                    <div className="flex items-center justify-between text-xs mb-1.5">
                      <span className="flex items-center gap-2 text-ink">
                        <span className="h-2 w-2 rounded-full shrink-0" style={{ background: tone }} />
                        {s.subject}
                      </span>
                      <span className="font-mono text-ink-60">{accuracy}%</span>
                    </div>
                    <div className="h-1.5 rounded-full bg-paper-muted overflow-hidden">
                      <div className="h-full rounded-full" style={{ width: `${accuracy}%`, background: tone }} />
                    </div>
                  </div>
                );
              })}
            </div>
          ) : (
            <p className="text-xs text-ink-60 leading-relaxed">
              No subject breakdown yet — this fills in once you&apos;ve attempted questions in at least one subject.
            </p>
          )}
        </Card>
        <Card className={learningDna?.has_data ? "" : "flex flex-col items-center justify-center text-center"}>
          <div className="flex items-center justify-between mb-3">
            <h4 className="font-serif text-sm font-semibold text-ink">Your Learning DNA</h4>
            {learningDna?.has_data && (
              <Link href="/student/learning-analysis" className="text-xs text-helix font-medium">
                View All
              </Link>
            )}
          </div>
          {learningDna?.has_data ? (
            <div className="space-y-4">
              {topMasteryTopics.map((t) => (
                <HelixProgress
                  key={`${t.subject}-${t.topic}`}
                  label={t.topic}
                  accuracyMastery={t.accuracy_mastery}
                  speedMastery={t.speed_mastery}
                  confidence={t.confidence}
                  questionsAttempted={t.questions_attempted}
                />
              ))}
            </div>
          ) : (
            <>
              <div className="flex h-12 w-12 items-center justify-center rounded-full bg-helix/10 text-helix my-3 mx-auto">
                <DnaIcon size={22} />
              </div>
              <p className="text-xs text-ink-60 leading-relaxed">
                Not enough attempts yet to chart your mastery per topic — this fills in as you complete tests.
              </p>
              <Link href="/student/learning-analysis" className="text-xs text-helix font-medium mt-3">
                See what&apos;s available today →
              </Link>
            </>
          )}
        </Card>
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
                  A baseline test covering Physics, Chemistry, Botany, and Zoology to identify strengths and weaknesses.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="space-y-1 text-xs text-ink-60">
                  <div>• 40 Questions (10 per subject)</div>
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
                  <div>• Physics, Chemistry, Botany, or Zoology</div>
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

      {/* Today's Plan / Upcoming Test / Recent Tests */}
      <section className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <ChecklistCard items={[]} />

        <Card>
          <div className="flex items-center justify-between mb-3">
            <h4 className="font-serif text-sm font-semibold text-ink">
              {inProgressTest ? "Continue Test" : "Upcoming Test"}
            </h4>
            <TrendingUpIcon size={14} className="text-rank" />
          </div>
          {inProgressTest ? (
            <>
              <p className="text-sm font-medium text-ink">{inProgressTest.test_type.toUpperCase()} Test</p>
              <p className="text-xs text-ink-60 mt-1">Started {formatDate(inProgressTest.created_at)} · in progress</p>
              <Link href={`/student/tests/${inProgressTest.id}`} className="block mt-4">
                <Button size="sm" fullWidth>Resume →</Button>
              </Link>
            </>
          ) : (
            <>
              <p className="text-xs text-ink-60 leading-relaxed">
                No test scheduled — test scheduling isn&apos;t wired up yet. Start one whenever you&apos;re ready.
              </p>
              <Link href="/student/tests/new" className="block mt-4">
                <Button variant="secondary" size="sm" fullWidth>Start a Test →</Button>
              </Link>
            </>
          )}
        </Card>

        <Card padding="none" className="overflow-hidden lg:col-span-1">
          <div className="flex items-center justify-between px-5 pt-5 pb-3">
            <h4 className="font-serif text-sm font-semibold text-ink">Recent Tests</h4>
            {tests.length > 0 && (
              <Link href="/student/history" className="text-xs text-helix font-medium">View All</Link>
            )}
          </div>
          {tests.length === 0 ? (
            <div className="px-5 pb-5">
              <EmptyState
                title="No test activity on record"
                description="Take your first Diagnostic Assessment or Practice Test to establish your NEET preparation baseline."
                actionLabel="Take Diagnostic Test"
                actionHref="/student/tests/new"
              />
            </div>
          ) : (
            <div className="divide-y divide-ink-60/10">
              {tests.slice(0, 4).map((t) => (
                <div key={t.id} className="flex items-center justify-between px-5 py-3 hover:bg-ink-60/5 transition-colors">
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-ink truncate">
                      {(t as unknown as { title?: string }).title || `${t.test_type.toUpperCase()} Test`}
                    </p>
                    <p className="text-xs text-ink-60 font-mono">{formatDate(t.created_at)}</p>
                  </div>
                  {t.status === "submitted" ? (
                    <Link href={`/student/tests/${t.id}/result`} className="shrink-0 text-xs text-helix font-medium">
                      Result →
                    </Link>
                  ) : (
                    <Link href={`/student/tests/${t.id}`} className="shrink-0 text-xs text-helix font-medium">
                      Resume →
                    </Link>
                  )}
                </div>
              ))}
            </div>
          )}
        </Card>
      </section>
    </PageContainer>
  );
};
