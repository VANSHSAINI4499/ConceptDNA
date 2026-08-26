"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import type { TestProgressionItem } from "@conceptdna/shared-types";
import { Card } from "@/components/Card";
import Badge from "@/components/Badge";
import Tabs from "@/components/Tabs";
import Button from "@/components/Button";
import { MetricChart } from "@/components/MetricChart";

interface ProgressClientProps {
  items: TestProgressionItem[];
}

const ALL_SUBJECTS = "all";

function subjectLabel(item: TestProgressionItem): string {
  return item.subject ?? "All Subjects";
}

function formatDate(dateStr: string): string {
  try {
    return new Date(dateStr).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
  } catch {
    return dateStr;
  }
}

export default function ProgressClient({ items }: ProgressClientProps) {
  // Ordered strictly by the real submission timestamp — never trusted from
  // whatever order the API happened to return (Attempt.submitted_at is the
  // one source of truth for "when did this happen").
  const chronological = useMemo(
    () => [...items].sort((a, b) => new Date(a.submitted_at).getTime() - new Date(b.submitted_at).getTime()),
    [items],
  );

  const subjects = useMemo(() => {
    const seen = new Set<string>();
    for (const item of chronological) seen.add(subjectLabel(item));
    return Array.from(seen).sort();
  }, [chronological]);

  const [activeSubject, setActiveSubject] = useState<string>(ALL_SUBJECTS);

  const filtered = useMemo(() => {
    if (activeSubject === ALL_SUBJECTS) return chronological;
    return chronological.filter((item) => subjectLabel(item) === activeSubject);
  }, [chronological, activeSubject]);

  const tabs = [
    { id: ALL_SUBJECTS, label: "All Subjects", count: chronological.length },
    ...subjects.map((subject) => ({
      id: subject,
      label: subject,
      count: chronological.filter((item) => subjectLabel(item) === subject).length,
    })),
  ];

  const chartData = useMemo(
    () =>
      filtered.map((item) => ({
        label: formatDate(item.submitted_at),
        value: item.accuracy_percentage ?? 0,
      })),
    [filtered],
  );

  return (
    <div className="space-y-6">
      <div className="bg-paper border border-ink-60/20 rounded-lg p-1.5 shadow-2xs overflow-x-auto">
        <Tabs tabs={tabs} activeTab={activeSubject} onChange={setActiveSubject} />
      </div>

      {filtered.length < 3 && (
        <Card className="p-4 flex items-center justify-between gap-4 flex-wrap">
          <p className="text-xs text-ink-60">
            {filtered.length === 1
              ? "1 completed attempt recorded. Complete a couple more to see a meaningful trend line."
              : "2 completed attempts recorded — showing a two-point trend. A few more attempts will make the trend more meaningful."}
          </p>
          <Link href="/student/tests/new">
            <Button size="sm" variant="secondary">Take Another Test →</Button>
          </Link>
        </Card>
      )}

      <MetricChart title="Accuracy Trend" data={chartData} type="sparkline" height={180} />

      <Card className="p-0 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-ink-60/20 bg-paper/60 text-ink-60 font-mono text-xs">
                <th className="py-3 px-5 font-normal">Test Type</th>
                <th className="py-3 px-4 font-normal">Subject / Scope</th>
                <th className="py-3 px-4 font-normal">Date</th>
                <th className="py-3 px-4 font-normal">Accuracy</th>
                <th className="py-3 px-5 font-normal text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-ink-60/10">
              {filtered.map((item) => (
                <tr key={item.attempt_id} className="hover:bg-ink-60/5 transition-colors">
                  <td className="py-3.5 px-5">
                    <Badge
                      tone={item.test_type === "diagnostic" ? "helix" : item.test_type === "mock" ? "rank" : "neutral"}
                    >
                      {item.test_type.toUpperCase()}
                    </Badge>
                  </td>
                  <td className="py-3.5 px-4 text-xs font-medium text-ink">{subjectLabel(item)}</td>
                  <td className="py-3.5 px-4 font-mono text-xs text-ink-60">{formatDate(item.submitted_at)}</td>
                  <td className="py-3.5 px-4 font-mono text-xs font-semibold text-ink">
                    {item.accuracy_percentage}%
                  </td>
                  <td className="py-3.5 px-5 text-right">
                    <Link href={`/student/tests/${item.test_id}/result`}>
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
