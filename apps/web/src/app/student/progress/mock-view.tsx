"use client";

import { useMemo } from "react";
import Link from "next/link";
import { Card } from "@/components/Card";
import Button from "@/components/Button";
import EmptyState from "@/components/EmptyState";
import { TrendingUpIcon } from "@/components/Icons";
import { formatDuration } from "@/lib/formatDuration";
import type { MockAttempt } from "./types";
import { byChronological, computeMockStats, formatDateLong, formatDateShort } from "./progress-utils";
import StatTile from "./stat-tile";
import TrendChart, { type TrendPoint } from "./trend-chart";

const MOCK_LINE_COLOR = "#8b5cf6"; // rank — matches the existing MOCK badge tone

interface MockViewProps {
  attempts: MockAttempt[];
}

export default function MockView({ attempts }: MockViewProps) {
  const chronological = useMemo(() => byChronological(attempts), [attempts]);
  const stats = useMemo(() => computeMockStats(chronological), [chronological]);

  if (chronological.length === 0) {
    return (
      <EmptyState
        icon={<TrendingUpIcon size={22} />}
        title="No mock tests yet"
        description="Complete a full-length mock to start tracking exam-simulation performance here."
        actionLabel="Take a Mock Test"
        actionHref="/student/tests/new"
      />
    );
  }

  const scorePoints: TrendPoint[] = chronological.map((a) => ({
    label: formatDateShort(a.submitted_at),
    value: a.score,
    tooltipTitle: `Full Mock Test — ${formatDateLong(a.submitted_at)}`,
    tooltipLines: [
      { label: "Score", value: `${a.score} / ${a.max_possible_score}` },
      { label: "Accuracy", value: a.accuracy_percentage !== null ? `${a.accuracy_percentage}%` : "—" },
      { label: "Time Taken", value: formatDuration(a.time_spent_seconds) },
    ],
  }));

  const scores = chronological.map((a) => a.score);
  const maxPossible = Math.max(...chronological.map((a) => a.max_possible_score), 1);
  const yMin = Math.min(0, ...scores);
  const yMax = Math.max(maxPossible, ...scores);

  return (
    <div className="space-y-6">
      <h3 className="font-serif text-sm font-semibold text-ink">Mock Test Performance</h3>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <StatTile
          label="Current Score"
          value={stats.currentScore !== null ? String(stats.currentScore) : "—"}
        />
        <StatTile
          label="Current Accuracy"
          value={stats.currentAccuracy !== null ? `${stats.currentAccuracy}%` : "—"}
          delta={stats.changeVsPrevious}
        />
        <StatTile label="Attempts" value={String(stats.attemptCount)} />
        <StatTile
          label="Latest Time Taken"
          value={formatDuration(chronological[chronological.length - 1].time_spent_seconds)}
        />
      </div>

      {chronological.length === 1 && (
        <Card className="p-4 text-xs text-ink-60">
          1 mock test recorded. Complete another attempt to start seeing your trend.
        </Card>
      )}

      <TrendChart
        title="Score Trend"
        subtitle="Raw score per mock, exam scoring scheme (+4 / -1)"
        points={scorePoints}
        yDomain={[yMin, yMax]}
        yTickFormat={(v) => String(Math.round(v))}
        color={MOCK_LINE_COLOR}
        height={chronological.length >= 3 ? 240 : 160}
      />

      <Card className="p-0 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-ink-60/20 bg-paper/60 text-ink-60 font-mono text-xs">
                <th className="py-3 px-5 font-normal">Attempt</th>
                <th className="py-3 px-4 font-normal">Date</th>
                <th className="py-3 px-4 font-normal">Score</th>
                <th className="py-3 px-4 font-normal">Accuracy</th>
                <th className="py-3 px-4 font-normal">Time Taken</th>
                <th className="py-3 px-5 font-normal text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-ink-60/10">
              {[...chronological].reverse().map((a, idx) => (
                <tr key={a.attempt_id} className="hover:bg-ink-60/5 transition-colors">
                  <td className="py-3 px-5 font-mono text-xs text-ink-60">#{chronological.length - idx}</td>
                  <td className="py-3 px-4 font-mono text-xs text-ink-60">{formatDateLong(a.submitted_at)}</td>
                  <td className="py-3 px-4 font-mono text-xs font-semibold text-ink">
                    {a.score} / {a.max_possible_score}
                  </td>
                  <td className="py-3 px-4 font-mono text-xs text-ink-60">
                    {a.accuracy_percentage !== null ? `${a.accuracy_percentage}%` : "—"}
                  </td>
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
    </div>
  );
}
