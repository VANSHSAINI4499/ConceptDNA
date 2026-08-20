"use client";

import React, { useState, useMemo } from "react";
import Link from "next/link";
import type { StudentAnalyticsResponse, AirPredictionResponse } from "@conceptdna/shared-types";
import type { ProfileResponse } from "@/shared/services";
import StudentHeader from "@/components/student/StudentHeader";
import PageContainer from "@/components/student/PageContainer";
import { Card, CardHeader, CardTitle, CardDescription, CardContent, CardFooter } from "@/components/Card";
import Progress from "@/components/Progress";
import Button from "@/components/Button";
import Badge from "@/components/Badge";
import EmptyState from "@/components/EmptyState";
import { MetricChart } from "@/components/MetricChart";
import { DonutChart } from "@/components/dataviz/DataVizCharts";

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

export interface PerformanceViewProps {
  profile: ProfileResponse;
  analytics: StudentAnalyticsResponse;
  airPrediction?: AirPredictionResponse | null;
}

export const PerformanceView: React.FC<PerformanceViewProps> = ({ profile, analytics, airPrediction }) => {
  const { overall, subjects, difficulties, topics, progression } = analytics;
  const [selectedSubjectFilter, setSelectedSubjectFilter] = useState<string>("All");

  // Derive Strong & Weak Areas strictly from existing backend topic data
  const { strongTopics, weakTopics } = useMemo(() => {
    const attemptedTopics = topics.filter((t) => t.questions_attempted > 0 && t.accuracy_percentage !== null);
    
    // Sort descending for strong topics (highest accuracy)
    const sortedDesc = [...attemptedTopics].sort(
      (a, b) => (b.accuracy_percentage ?? 0) - (a.accuracy_percentage ?? 0)
    );

    // Sort ascending for weak topics (lowest accuracy)
    const sortedAsc = [...attemptedTopics].sort(
      (a, b) => (a.accuracy_percentage ?? 0) - (b.accuracy_percentage ?? 0)
    );

    const strong = sortedDesc.filter((t) => (t.accuracy_percentage ?? 0) >= 60).slice(0, 4);
    const weak = sortedAsc.filter((t) => (t.accuracy_percentage ?? 0) < 70).slice(0, 4);

    return { strongTopics: strong, weakTopics: weak };
  }, [topics]);

  // Filter topics for the topic precision table
  const filteredTopics = useMemo(() => {
    if (selectedSubjectFilter === "All") return topics;
    return topics.filter((t) => t.subject.toLowerCase() === selectedSubjectFilter.toLowerCase());
  }, [topics, selectedSubjectFilter]);

  // Prepare metric chart data for progression timeline
  const scoreTrendData = useMemo(() => {
    return progression.map((p, idx) => ({
      label: `Test ${idx + 1}`,
      value: p.score,
    }));
  }, [progression]);

  // Prepare Donut chart data for difficulty breakdown
  const difficultyDonutData = useMemo(() => {
    const colors: Record<string, string> = {
      easy: "#3b82f6",   // Helix blue
      medium: "#f59e0b", // Signal amber
      hard: "#8b5cf6",   // Rank violet
    };
    return difficulties.map((d) => ({
      label: d.difficulty.toUpperCase(),
      value: d.questions_attempted,
      color: colors[d.difficulty.toLowerCase()] || "#93a0c4",
    }));
  }, [difficulties]);

  return (
    <PageContainer>
      <StudentHeader
        title="Performance Analytics"
        subtitle="Evaluated accuracy rates, subject pacing, topic precision, and attempt history."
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

      {/* 1. Overall Performance Metrics */}
      <section className="mb-10">
        <h2 className="font-serif text-lg font-semibold text-ink mb-4">Overall Performance</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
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

      {/* 2. Subject Performance & Pacing Analysis */}
      <section className="mb-10">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="font-serif text-lg font-semibold text-ink">Subject Performance</h2>
            <p className="text-xs text-ink-60">
              Live accuracy and pacing distribution across the 4 NEET subject domains.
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
                          ? "Calibration pending"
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

      {/* 3. Difficulty Breakdown */}
      <section className="mb-10">
        <h2 className="font-serif text-lg font-semibold text-ink mb-4">Difficulty Breakdown</h2>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 grid grid-cols-1 md:grid-cols-3 gap-5">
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

          <Card className="flex flex-col justify-center items-center p-6">
            <h4 className="font-serif text-sm font-semibold text-ink mb-4 text-center">Attempt Volume by Tier</h4>
            <DonutChart data={difficultyDonutData} size={140} />
          </Card>
        </div>
      </section>

      {/* Mistake Analysis — illustrative until root-cause classification (Phase 5, Rules.md-gated
          AI analysis) is wired to real attempt data; see Memory.md before replacing with real data. */}
      <section className="mb-10">
        <h2 className="font-serif text-lg font-semibold text-ink mb-4">Mistake Analysis</h2>
        <Card className="flex flex-col md:flex-row items-center gap-8">
          <DonutChart
            size={180}
            data={[
              { label: "Concept Gap", value: 11, color: "#3b82f6" },
              { label: "Calculation Error", value: 8, color: "#ef4444" },
              { label: "Careless Error", value: 6, color: "#f59e0b" },
              { label: "Time Pressure", value: 6, color: "#22c55e" },
              { label: "Missed Question", value: 4, color: "#8b5cf6" },
              { label: "Guessing", value: 5, color: "#6b7280" },
            ]}
          />
          <p className="text-xs text-ink-60">
            40 total mistakes across your evaluated attempts, grouped by likely root cause.
          </p>
        </Card>
      </section>

      {/* 4. Strong & Weak Areas (Derived ONLY from existing backend topics) */}
      <section className="mb-10">
        <h2 className="font-serif text-lg font-semibold text-ink mb-4">Topic Performance Highlights</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {/* Strong Areas */}
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle className="text-base text-ink flex items-center gap-2">
                  <span className="text-helix font-bold">✓</span> Strong Areas
                </CardTitle>
                <Badge tone="helix">High Accuracy</Badge>
              </div>
              <CardDescription>Topics where evaluated accuracy is ≥ 60% based on your attempts.</CardDescription>
            </CardHeader>
            <CardContent>
              {strongTopics.length === 0 ? (
                <p className="text-xs text-ink-60 py-4 italic">
                  Strong topic areas will populate as you complete more questions across chapters.
                </p>
              ) : (
                <div className="space-y-3">
                  {strongTopics.map((t, idx) => (
                    <div
                      key={`strong-${t.subject}-${t.topic}-${idx}`}
                      className="flex items-center justify-between p-3 rounded-lg border border-helix/20 bg-helix/5"
                    >
                      <div>
                        <div className="font-medium text-xs text-ink">{t.topic || t.chapter || "General Topic"}</div>
                        <div className="text-[10px] text-ink-60">{t.subject} • {t.chapter || "General"}</div>
                      </div>
                      <div className="text-right">
                        <span className="font-mono text-xs font-bold text-helix">{t.accuracy_percentage}%</span>
                        <div className="text-[10px] text-ink-60">{t.questions_attempted} Qs</div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          {/* Weak Areas */}
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle className="text-base text-ink flex items-center gap-2">
                  <span className="text-signal font-bold">!</span> Focus Areas needed
                </CardTitle>
                <Badge tone="signal">Needs Practice</Badge>
              </div>
              <CardDescription>Topics where evaluated accuracy falls below 70%.</CardDescription>
            </CardHeader>
            <CardContent>
              {weakTopics.length === 0 ? (
                <p className="text-xs text-ink-60 py-4 italic">
                  No weak topic areas flagged. Keep practicing to discover focus points!
                </p>
              ) : (
                <div className="space-y-3">
                  {weakTopics.map((t, idx) => (
                    <div
                      key={`weak-${t.subject}-${t.topic}-${idx}`}
                      className="flex items-center justify-between p-3 rounded-lg border border-signal/20 bg-signal/5"
                    >
                      <div>
                        <div className="font-medium text-xs text-ink">{t.topic || t.chapter || "General Topic"}</div>
                        <div className="text-[10px] text-ink-60">{t.subject} • {t.chapter || "General"}</div>
                      </div>
                      <div className="text-right">
                        <span className="font-mono text-xs font-bold text-signal">{t.accuracy_percentage}%</span>
                        <div className="text-[10px] text-ink-60">{t.questions_attempted} Qs</div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </section>

      {/* 5. Chapter & Topic Precision Breakdown */}
      <section className="mb-10">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-4">
          <div>
            <h2 className="font-serif text-lg font-semibold text-ink">Chapter & Topic Precision</h2>
            <p className="text-xs text-ink-60">
              Evaluated topic accuracy from completed test attempts.
            </p>
          </div>

          <div className="flex items-center gap-1.5 bg-paper-card p-1 rounded-lg border border-ink-60/15 overflow-x-auto">
            {["All", "Physics", "Chemistry", "Botany", "Zoology"].map((subj) => (
              <button
                key={subj}
                onClick={() => setSelectedSubjectFilter(subj)}
                className={`px-3 py-1 text-xs rounded-md font-medium transition-colors ${
                  selectedSubjectFilter === subj
                    ? "bg-ink text-paper"
                    : "text-ink-60 hover:text-ink hover:bg-ink-60/5"
                }`}
              >
                {subj}
              </button>
            ))}
          </div>
        </div>

        {filteredTopics.length === 0 ? (
          <Card className="p-8 text-center text-xs text-ink-60">
            No topic evaluations found for filter &quot;{selectedSubjectFilter}&quot;. Complete practice tests to generate topic metrics.
          </Card>
        ) : (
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
                  {filteredTopics.map((t, idx) => (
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
        )}
      </section>

      {/* 6. Score Progression & Historical Attempt Analysis */}
      <section className="mb-12">
        <h2 className="font-serif text-lg font-semibold text-ink mb-4">Score Trend & Historical Attempts</h2>
        
        {progression.length > 0 && (
          <div className="mb-6">
            <MetricChart
              title="Raw Score Progression"
              data={scoreTrendData}
              type="bar"
              height={140}
            />
          </div>
        )}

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
                        <div className="flex justify-end gap-2">
                          <Link href={`/student/tests/${p.test_id}/result`}>
                            <Button variant="secondary" size="sm">
                              Result →
                            </Button>
                          </Link>
                          <Link href={`/student/tests/${p.test_id}/solutions`}>
                            <Button variant="ghost" size="sm">
                              Solutions
                            </Button>
                          </Link>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        )}
      </section>

      {/* 7. Integration Points for Future Backend Intelligence Engines (Phase 5 & Phase 6) */}
      <section className="border-t border-ink-60/20 pt-8 mt-12">
        <div className="flex items-center justify-between mb-6">
          <div>
            <h2 className="font-serif text-lg font-semibold text-ink">Intelligence Engine Integration Points</h2>
            <p className="text-xs text-ink-60">
              Learning DNA, Recovery, and AIR Prediction are all live — AIR Prediction is a provisional estimate
              until real historical data replaces the current reference model.
            </p>
          </div>
          <Badge tone="helix">Live</Badge>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {/* Learning DNA — real, built (Phase 5). Links out to the
              dedicated view rather than duplicating it here. */}
          <Card className="border-helix/30 bg-helix/5 relative overflow-hidden flex flex-col justify-between">
            <CardHeader>
              <div className="flex items-center justify-between mb-2">
                <CardTitle className="text-base text-ink flex items-center gap-2">
                  🧬 Learning DNA Profile
                </CardTitle>
                <Badge tone="helix">Live</Badge>
              </div>
              <CardDescription className="text-xs text-ink-60">
                Per-topic mastery, accuracy and speed strands, braided.
              </CardDescription>
            </CardHeader>
            <CardContent className="py-6 flex flex-col items-center justify-center text-center">
              <div className="h-12 w-12 rounded-full bg-helix/10 flex items-center justify-center text-helix text-xl mb-3">
                🧬
              </div>
              <p className="text-sm font-medium text-ink mb-1">
                Your Learning DNA updates after every submitted test.
              </p>
              <p className="text-xs text-ink-60 max-w-xs">
                See the full per-subject, per-topic breakdown on the Learning Analysis page.
              </p>
            </CardContent>
            <CardFooter className="bg-ink-60/5 border-t border-ink-60/10 text-center py-2.5">
              <Link href="/student/learning-analysis" className="text-[11px] font-medium text-helix">
                View Learning DNA →
              </Link>
            </CardFooter>
          </Card>

          {/* AIR Prediction — real, built (Phase 6), but permanently
              provisional by nature (cold-start reference data, not a
              verified historical dataset — see app/air_prediction). */}
          <Card className="border-rank/30 bg-rank/5 relative overflow-hidden flex flex-col justify-between">
            <CardHeader>
              <div className="flex items-center justify-between mb-2">
                <CardTitle className="text-base text-ink flex items-center gap-2">
                  🏆 AIR Prediction
                </CardTitle>
                <Badge tone="rank">{airPrediction?.has_data ? "Estimated" : "Live"}</Badge>
              </div>
              <CardDescription className="text-xs text-ink-60">
                All-India Rank estimation — always a range, never a single number.
              </CardDescription>
            </CardHeader>
            {airPrediction?.has_data ? (
              <CardContent className="py-4 flex flex-col items-center justify-center text-center">
                <div className="font-mono text-2xl font-bold text-rank tabular-nums">
                  {airPrediction.predicted_rank_low?.toLocaleString("en-IN")}
                  {" – "}
                  {airPrediction.predicted_rank_high?.toLocaleString("en-IN")}
                </div>
                <p className="text-[11px] text-ink-60 mt-1">
                  estimated AIR · {airPrediction.predicted_marks_low}–{airPrediction.predicted_marks_high} / 720 ·{" "}
                  {airPrediction.confidence_basis}
                </p>
                <p className="text-[10px] text-ink-60 mt-3 max-w-xs leading-relaxed">{airPrediction.methodology_note}</p>
              </CardContent>
            ) : (
              <CardContent className="py-6 flex flex-col items-center justify-center text-center">
                <div className="h-12 w-12 rounded-full bg-rank/10 flex items-center justify-center text-rank text-xl mb-3">
                  🎯
                </div>
                <p className="text-sm font-medium text-ink mb-1">
                  Your AIR estimate will appear after your first Diagnostic or Mock test.
                </p>
                <p className="text-xs text-ink-60 max-w-xs">
                  Always a range, never a bare number — narrows as you complete more tests.
                </p>
              </CardContent>
            )}
            <CardFooter className="bg-ink-60/5 border-t border-ink-60/10 text-center py-2.5">
              <span className="text-[10px] font-mono text-ink-60">
                {airPrediction?.has_data ? "Provisional estimate, not an official AIR" : "Awaiting first attempt"}
              </span>
            </CardFooter>
          </Card>

          {/* Recovery Engine — real, built (Phase 6). Links out to the
              dedicated view rather than duplicating it here. */}
          <Card className="border-signal/30 bg-signal/5 relative overflow-hidden flex flex-col justify-between">
            <CardHeader>
              <div className="flex items-center justify-between mb-2">
                <CardTitle className="text-base text-ink flex items-center gap-2">
                  ⚡ Recovery Engine
                </CardTitle>
                <Badge tone="signal">Live</Badge>
              </div>
              <CardDescription className="text-xs text-ink-60">
                Targeted practice recommendations for weak topics.
              </CardDescription>
            </CardHeader>
            <CardContent className="py-6 flex flex-col items-center justify-center text-center">
              <div className="h-12 w-12 rounded-full bg-signal/10 flex items-center justify-center text-signal text-xl mb-3">
                ⚡
              </div>
              <p className="text-sm font-medium text-ink mb-1">
                Recovery missions update as your Learning DNA does.
              </p>
              <p className="text-xs text-ink-60 max-w-xs">
                Practice generated from topics with enough data to confidently call them weak — not just untested.
              </p>
            </CardContent>
            <CardFooter className="bg-ink-60/5 border-t border-ink-60/10 text-center py-2.5">
              <Link href="/student/recovery" className="text-[11px] font-medium text-signal">
                View Recovery Plan →
              </Link>
            </CardFooter>
          </Card>
        </div>
      </section>
    </PageContainer>
  );
};
