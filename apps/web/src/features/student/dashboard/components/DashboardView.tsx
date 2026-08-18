import React from "react";
import Link from "next/link";
import type { TestResponse, StudentAnalyticsResponse } from "@conceptdna/shared-types";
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
import { RadarChart } from "@/components/dataviz/DataVizCharts";
import { SparklesIcon, TrendingUpIcon } from "@/components/Icons";

// Illustrative until per-subject accuracy is wired from StudentAnalyticsResponse.subjects
// into this component's props — see Memory.md before changing.
const SUBJECT_PERFORMANCE = [
  { name: "Physics", accuracy: 74, tone: "#3b82f6" },
  { name: "Chemistry", accuracy: 80, tone: "#ef4444" },
  { name: "Botany", accuracy: 86, tone: "#22c55e" },
  { name: "Zoology", accuracy: 79, tone: "#8b5cf6" },
];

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
  overall: StudentAnalyticsResponse["overall"] | null;
}

export const DashboardView: React.FC<DashboardViewProps> = ({ profile, tests, overall }) => {
  const completedTests = tests.filter((t) => t.status === "submitted");
  const completedTestsCount = completedTests.length;
  const questionsSolvedCount = overall?.questions_attempted ?? 0;
  const accuracyPercentage = overall?.accuracy_percentage ?? null;
  const avgTimePerQuestion = overall?.average_time_per_question_seconds ?? null;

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

      {/* Parental Consent Notice if Minor */}
      {profile.is_minor && profile.consent_status !== "verified" && (
        <div className="mb-8 rounded-lg border border-signal/40 bg-signal/10 p-4 text-sm text-ink">
          <div className="font-semibold text-signal">Parental consent pending verification</div>
          <p className="mt-1 text-ink-60 leading-relaxed">
            Parental consent is pending review. You can explore the workspace and practice questions while your account verification is in progress.
          </p>
        </div>
      )}

      {/* Insight banner */}
      <div className="mb-6 flex items-start gap-3 rounded-lg bg-helix/5 border border-helix/15 p-4">
        <SparklesIcon size={18} className="text-helix shrink-0 mt-0.5" />
        <p className="text-sm text-ink">
          {accuracyPercentage !== null
            ? "Your recent performance shows an opportunity to improve time management in Physics."
            : "Take your first Diagnostic Test to unlock a personalized performance snapshot."}
        </p>
      </div>

      {/* Stat strip (6 cards) + Next Best Step */}
      <section className="mb-10 grid grid-cols-1 lg:grid-cols-[1fr_320px] gap-6">
        <div className="grid grid-cols-2 md:grid-cols-3 gap-5">
          <StatCard label="NEET Predicted Score" value="612" unit="/ 720" tone="rank" />
          <StatCard label="Platform Rank" value="#4,821" tone="rank" />
          <StatCard
            label="Overall Accuracy"
            value={accuracyPercentage !== null ? `${Math.round(accuracyPercentage)}%` : "—"}
            tone="helix"
          />
          <StatCard
            label="Avg Time / Question"
            value={avgTimePerQuestion ? Math.round(avgTimePerQuestion) : "52"}
            unit="sec"
            tone="helix"
          />
          <StatCard label="Tests Completed" value={completedTestsCount} tone="helix" />
          <StatCard label="Questions Attempted" value={questionsSolvedCount} tone="helix" />
        </div>

        <Card className="flex flex-col">
          <h4 className="font-serif text-sm font-semibold text-ink">Your Next Best Step</h4>
          <div className="mt-3 flex-1">
            <p className="text-sm font-medium text-ink">Physics — Laws of Motion</p>
            <p className="text-xs text-ink-60 mt-0.5">Recommended Practice</p>
            <p className="text-xs text-ink-60 mt-3 leading-relaxed">
              Accuracy is good, but you are spending more time than expected on application-based questions.
            </p>
          </div>
          <Link href="/student/practice" className="mt-4">
            <Button size="sm" fullWidth>Practice Now →</Button>
          </Link>
        </Card>
      </section>

      {/* Trend / Subject Performance / Learning DNA */}
      <section className="mb-10 grid grid-cols-1 lg:grid-cols-3 gap-6">
        <MetricChart
          title="Your Preparation Trend"
          type="sparkline"
          data={
            completedTests.length > 0
              ? completedTests.slice(0, 6).map((t, i) => ({ label: `T${i + 1}`, value: t.question_count ?? 0 }))
              : [
                  { label: "T1", value: 529 },
                  { label: "T2", value: 545 },
                  { label: "T3", value: 560 },
                  { label: "T4", value: 590 },
                  { label: "T5", value: 612 },
                ]
          }
        />
        <Card>
          <div className="flex items-center justify-between mb-4">
            <h4 className="font-serif text-sm font-semibold text-ink">Subject Performance</h4>
            <Link href="/student/performance" className="text-xs text-helix font-medium">View All</Link>
          </div>
          <div className="space-y-4">
            {SUBJECT_PERFORMANCE.map((s) => (
              <div key={s.name}>
                <div className="flex items-center justify-between text-xs mb-1.5">
                  <span className="flex items-center gap-2 text-ink">
                    <span className="h-2 w-2 rounded-full shrink-0" style={{ background: s.tone }} />
                    {s.name}
                  </span>
                  <span className="font-mono text-ink-60">{s.accuracy}%</span>
                </div>
                <div className="h-1.5 rounded-full bg-paper-muted overflow-hidden">
                  <div className="h-full rounded-full" style={{ width: `${s.accuracy}%`, background: s.tone }} />
                </div>
              </div>
            ))}
          </div>
        </Card>
        <Card className="flex flex-col items-center">
          <h4 className="font-serif text-sm font-semibold text-ink self-start mb-2">Your Learning DNA</h4>
          <RadarChart
            tone="rank"
            data={[
              { label: "Accuracy", value: 78 },
              { label: "Time Management", value: 52 },
              { label: "Concept Strength", value: 70 },
              { label: "Consistency", value: 64 },
              { label: "Question Selection", value: 58 },
              { label: "Mistake Pattern", value: 45 },
            ]}
          />
          <Link href="/student/learning-analysis" className="text-xs text-helix font-medium mt-2">
            Explore Full Analysis →
          </Link>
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
        <ChecklistCard
          items={[
            { task: "Physics Practice - 20 Questions", done: true },
            { task: "Review Mistakes - 10 min", done: true },
            { task: "Chemistry Revision - 15 min", done: false },
            { task: "Biology Practice - 20 Questions", done: false },
          ]}
        />

        <Card>
          <div className="flex items-center justify-between mb-3">
            <h4 className="font-serif text-sm font-semibold text-ink">Upcoming Test</h4>
            <TrendingUpIcon size={14} className="text-rank" />
          </div>
          <p className="text-sm font-medium text-ink">NEET Full Test #05</p>
          <p className="text-xs text-ink-60 mt-1">Sunday, 24 August 2026 · 10:00 AM</p>
          <div className="mt-4 flex items-center gap-2">
            <span className="font-mono text-2xl font-bold text-rank">24</span>
            <span className="text-xs text-ink-60">days left</span>
          </div>
          <Link href="/student/tests" className="block mt-4">
            <Button variant="secondary" size="sm" fullWidth>View Details →</Button>
          </Link>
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
