"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { Card } from "@/components/Card";
import Button from "@/components/Button";
import EmptyState from "@/components/EmptyState";
import { TrendingUpIcon } from "@/components/Icons";
import { formatDuration } from "@/lib/formatDuration";
import type { PracticeAttempt } from "./types";
import {
  avgSecondsPerQuestion,
  byChronological,
  computePracticeStats,
  formatDateLong,
  formatDateShort,
  subjectLabel,
} from "./progress-utils";
import StatTile from "./stat-tile";
import TrendChart, { type TrendPoint } from "./trend-chart";

const PRACTICE_LINE_COLOR = "#3b82f6"; // helix — the brand's primary accent
const TIME_LINE_COLOR = "#f59e0b"; // signal — a distinct entity from accuracy, not a repaint

interface PracticeViewProps {
  attempts: PracticeAttempt[];
}

export default function PracticeView({ attempts }: PracticeViewProps) {
  const chronological = useMemo(() => byChronological(attempts), [attempts]);

  const subjects = useMemo(() => {
    const seen = new Set<string>();
    for (const a of chronological) seen.add(subjectLabel(a.subject));
    return Array.from(seen).sort();
  }, [chronological]);

  const [subjectFilter, setSubjectFilter] = useState<string>("all");

  const filtered = useMemo(() => {
    const eligible = chronological.filter((a) => a.accuracy_percentage !== null);
    if (subjectFilter === "all") return eligible;
    return eligible.filter((a) => subjectLabel(a.subject) === subjectFilter);
  }, [chronological, subjectFilter]);

  const stats = useMemo(() => computePracticeStats(filtered), [filtered]);

  if (chronological.length === 0) {
    return (
      <EmptyState
        icon={<TrendingUpIcon size={22} />}
        title="No practice attempts yet"
        description="Complete a practice test to start tracking your learning progress here."
        actionLabel="Start Practice"
        actionHref="/student/practice"
      />
    );
  }

  const accuracyPoints: TrendPoint[] = filtered.map((a) => ({
    label: formatDateShort(a.submitted_at),
    value: a.accuracy_percentage as number,
    tooltipTitle: `${subjectLabel(a.subject)} Practice — ${formatDateLong(a.submitted_at)}`,
    tooltipLines: [
      { label: "Accuracy", value: `${a.accuracy_percentage}%` },
      { label: "Score", value: `${a.score} / ${a.max_possible_score}` },
      { label: "Time Taken", value: formatDuration(a.time_spent_seconds) },
    ],
  }));

  const timePoints: TrendPoint[] = filtered
    .map((a) => {
      const avgTime = avgSecondsPerQuestion(a);
      if (avgTime === null) return null;
      return {
        label: formatDateShort(a.submitted_at),
        value: Math.round(avgTime),
        tooltipTitle: `${subjectLabel(a.subject)} Practice — ${formatDateLong(a.submitted_at)}`,
        tooltipLines: [{ label: "Avg Time / Question", value: `${Math.round(avgTime)}s` }],
      };
    })
    .filter((p): p is TrendPoint => p !== null);

  const maxTime = Math.max(1, ...timePoints.map((p) => p.value));

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <h3 className="font-serif text-sm font-semibold text-ink">Practice Progress</h3>
        <label className="flex items-center gap-2 text-xs text-ink-60">
          Subject
          <select
            value={subjectFilter}
            onChange={(e) => setSubjectFilter(e.target.value)}
            className="rounded-md border border-ink-60/20 bg-paper-card px-2.5 py-1.5 text-xs text-ink focus:outline-none focus:ring-2 focus:ring-helix/40"
          >
            <option value="all">All Subjects</option>
            {subjects.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </label>
      </div>

      {filtered.length === 0 ? (
        <EmptyState
          title="No evaluated attempts for this subject"
          description="This subject has practice sessions on record, but none with questions actually answered yet."
        />
      ) : (
        <>
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
            <StatTile label="Current Accuracy" value={stats.current !== null ? `${stats.current}%` : "—"} />
            <StatTile label="Previous Accuracy" value={stats.previous !== null ? `${stats.previous}%` : "—"} />
            <StatTile
              label="Improvement"
              value={stats.improvementSinceFirst !== null ? `${stats.improvementSinceFirst}%` : "—"}
              delta={stats.improvementSinceFirst}
            />
            <StatTile label="Best Accuracy" value={stats.best !== null ? `${stats.best}%` : "—"} />
            <StatTile
              label="Avg Time / Question"
              value={stats.avgTimePerQuestion !== null ? `${Math.round(stats.avgTimePerQuestion)}s` : "—"}
            />
            <StatTile label="Attempts" value={String(stats.attemptCount)} />
          </div>

          {filtered.length === 1 && (
            <Card className="p-4 text-xs text-ink-60">
              1 practice attempt recorded. Complete another attempt to start seeing your trend.
            </Card>
          )}

          <TrendChart
            title="Accuracy Trend"
            subtitle="Correct ÷ questions attempted, per practice session"
            points={accuracyPoints}
            yDomain={[0, 100]}
            yTickFormat={(v) => `${Math.round(v)}%`}
            color={PRACTICE_LINE_COLOR}
            height={filtered.length >= 3 ? 240 : 160}
          />

          {timePoints.length > 0 && (
            <TrendChart
              title="Time Efficiency"
              subtitle="Average time spent per question"
              points={timePoints}
              yDomain={[0, Math.ceil((maxTime * 1.2) / 10) * 10]}
              yTickFormat={(v) => formatDuration(Math.round(v))}
              color={TIME_LINE_COLOR}
              height={filtered.length >= 3 ? 200 : 150}
            />
          )}

          <Card className="p-0 overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-ink-60/20 bg-paper/60 text-ink-60 font-mono text-xs">
                    <th className="py-3 px-5 font-normal">Subject</th>
                    <th className="py-3 px-4 font-normal">Date</th>
                    <th className="py-3 px-4 font-normal">Accuracy</th>
                    <th className="py-3 px-4 font-normal">Time Taken</th>
                    <th className="py-3 px-5 font-normal text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-ink-60/10">
                  {[...filtered].reverse().map((a) => (
                    <tr key={a.attempt_id} className="hover:bg-ink-60/5 transition-colors">
                      <td className="py-3 px-5 text-xs font-medium text-ink">{subjectLabel(a.subject)}</td>
                      <td className="py-3 px-4 font-mono text-xs text-ink-60">{formatDateLong(a.submitted_at)}</td>
                      <td className="py-3 px-4 font-mono text-xs font-semibold text-ink">{a.accuracy_percentage}%</td>
                      <td className="py-3 px-4 font-mono text-xs text-ink-60">{formatDuration(a.time_spent_seconds)}</td>
                      <td className="py-3 px-5 text-right">
                        <Link href={`/student/tests/${a.test_id}/result`}>
                          <Button variant="ghost" size="sm">View Report</Button>
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
