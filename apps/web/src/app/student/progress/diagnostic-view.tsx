"use client";

import { useMemo } from "react";
import Link from "next/link";
import { Card, CardHeader, CardTitle, CardDescription } from "@/components/Card";
import Button from "@/components/Button";
import Badge from "@/components/Badge";
import EmptyState from "@/components/EmptyState";
import ProgressBar from "@/components/Progress";
import { TrendingUpIcon } from "@/components/Icons";
import { formatDuration } from "@/lib/formatDuration";
import type { DiagnosticAttemptView } from "./types";
import { byChronological, formatDateLong, round1 } from "./progress-utils";

interface DiagnosticViewProps {
  attempts: DiagnosticAttemptView[];
}

export default function DiagnosticView({ attempts }: DiagnosticViewProps) {
  const chronological = useMemo(() => byChronological(attempts), [attempts]);

  if (chronological.length === 0) {
    return (
      <EmptyState
        icon={<TrendingUpIcon size={22} />}
        title="No diagnostic assessment yet"
        description="Take the diagnostic assessment to establish your performance baseline across all four subjects."
        actionLabel="Take Diagnostic Test"
        actionHref="/student/tests/new"
      />
    );
  }

  const latest = chronological[chronological.length - 1];
  const earlier = chronological.slice(0, -1);
  const previous = earlier[earlier.length - 1] ?? null;

  const attemptedSubjects = latest.subject_breakdown.filter((s) => s.total > 0);
  const weakest = [...attemptedSubjects]
    .filter((s) => s.accuracy_percentage !== null)
    .sort((a, b) => (a.accuracy_percentage as number) - (b.accuracy_percentage as number))
    .slice(0, 2);

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3 flex-wrap">
        <h3 className="font-serif text-sm font-semibold text-ink">
          {chronological.length === 1 ? "Baseline Assessment" : "Latest Diagnostic Assessment"}
        </h3>
        <Badge tone="helix">{formatDateLong(latest.submitted_at)}</Badge>
      </div>

      <p className="text-xs text-ink-60 max-w-2xl">
        {chronological.length === 1
          ? "This is your baseline. Future diagnostic assessments and practice/mock performance will be compared against it."
          : `Comparing against your previous diagnostic on ${previous ? formatDateLong(previous.submitted_at) : ""}.`}
      </p>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        <Card className="p-5">
          <CardHeader className="mb-2">
            <CardDescription>Baseline Accuracy</CardDescription>
            <CardTitle className="font-mono text-3xl tabular-nums text-helix">
              {latest.accuracy_percentage !== null ? `${latest.accuracy_percentage}%` : "—"}
            </CardTitle>
          </CardHeader>
          {previous && previous.accuracy_percentage !== null && latest.accuracy_percentage !== null && (
            <DeltaLine current={latest.accuracy_percentage} previous={previous.accuracy_percentage} />
          )}
        </Card>
        <Card className="p-5">
          <CardHeader className="mb-2">
            <CardDescription>Score</CardDescription>
            <CardTitle className="font-mono text-3xl tabular-nums text-ink">
              {latest.score}
              <span className="text-base text-ink-60 font-normal"> / {latest.max_possible_score}</span>
            </CardTitle>
          </CardHeader>
        </Card>
        <Card className="p-5">
          <CardHeader className="mb-2">
            <CardDescription>Time Taken</CardDescription>
            <CardTitle className="font-mono text-3xl tabular-nums text-ink">
              {formatDuration(latest.time_taken_seconds)}
            </CardTitle>
          </CardHeader>
        </Card>
      </div>

      <Card className="p-6">
        <h4 className="font-serif text-sm font-semibold text-ink mb-4">Subject-wise Performance</h4>
        {attemptedSubjects.length === 0 ? (
          <p className="text-xs text-ink-60">No questions were answered in this diagnostic attempt.</p>
        ) : (
          <div className="space-y-4">
            {attemptedSubjects.map((s) => (
              <ProgressBar
                key={s.subject}
                value={s.accuracy_percentage ?? 0}
                tone="helix"
                size="sm"
                label={`${s.subject} (${s.correct}/${s.total})`}
              />
            ))}
          </div>
        )}
      </Card>

      {weakest.length > 0 && (
        <Card className="p-5 border-signal/25 bg-signal/5">
          <h4 className="font-serif text-sm font-semibold text-ink mb-3">Weakest Subjects</h4>
          <div className="flex flex-wrap gap-2">
            {weakest.map((s) => (
              <Badge key={s.subject} tone="signal">
                {s.subject}: {s.accuracy_percentage}%
              </Badge>
            ))}
          </div>
        </Card>
      )}

      <div className="flex justify-end">
        <Link href={`/student/tests/${latest.test_id}/result`}>
          <Button variant="secondary" size="sm">View Full Report →</Button>
        </Link>
      </div>

      {earlier.length > 0 && (
        <Card className="p-0 overflow-hidden">
          <div className="p-4 border-b border-ink-60/10">
            <h4 className="font-serif text-sm font-semibold text-ink">Earlier Diagnostic Attempts</h4>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-ink-60/20 bg-paper/60 text-ink-60 font-mono text-xs">
                  <th className="py-3 px-5 font-normal">Date</th>
                  <th className="py-3 px-4 font-normal">Score</th>
                  <th className="py-3 px-4 font-normal">Accuracy</th>
                  <th className="py-3 px-5 font-normal text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-ink-60/10">
                {[...earlier].reverse().map((a) => (
                  <tr key={a.attempt_id} className="hover:bg-ink-60/5 transition-colors">
                    <td className="py-3 px-5 font-mono text-xs text-ink-60">{formatDateLong(a.submitted_at)}</td>
                    <td className="py-3 px-4 font-mono text-xs font-semibold text-ink">
                      {a.score} / {a.max_possible_score}
                    </td>
                    <td className="py-3 px-4 font-mono text-xs text-ink-60">
                      {a.accuracy_percentage !== null ? `${a.accuracy_percentage}%` : "—"}
                    </td>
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
      )}
    </div>
  );
}

function DeltaLine({ current, previous }: { current: number; previous: number }) {
  const delta = round1(current - previous);
  if (delta === 0) return <p className="text-xs text-ink-60">No change vs previous diagnostic.</p>;
  return (
    <p className={`text-xs font-mono font-semibold ${delta > 0 ? "text-helix" : "text-signal"}`}>
      {delta > 0 ? "+" : ""}
      {delta}% vs previous diagnostic
    </p>
  );
}
