"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import type { TestResponse } from "@conceptdna/shared-types";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/Card";
import Button from "@/components/Button";
import Badge from "@/components/Badge";
import Tabs from "@/components/Tabs";
import EmptyState from "@/components/EmptyState";
import DownloadReportButton from "@/components/student/DownloadReportButton";
import { formatDuration } from "@/lib/formatDuration";

interface HistoryClientProps {
  initialTests: TestResponse[];
  accessToken: string;
}

type FilterType = "all" | "mock" | "practice" | "diagnostic";

function formatDate(dateStr: string): string {
  try {
    const d = new Date(dateStr);
    return d.toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return dateStr;
  }
}

export default function HistoryClient({ initialTests, accessToken }: HistoryClientProps) {
  const [activeFilter, setActiveFilter] = useState<FilterType>("all");

  const counts = useMemo(() => {
    const mock = initialTests.filter((t) => t.test_type === "mock").length;
    const practice = initialTests.filter((t) => t.test_type === "practice").length;
    const diagnostic = initialTests.filter((t) => t.test_type === "diagnostic").length;
    return { all: initialTests.length, mock, practice, diagnostic };
  }, [initialTests]);

  const filteredTests = useMemo(() => {
    if (activeFilter === "all") return initialTests;
    return initialTests.filter((t) => t.test_type === activeFilter);
  }, [initialTests, activeFilter]);

  const tabs = [
    { id: "all", label: "All Tests", count: counts.all },
    { id: "diagnostic", label: "Diagnostic", count: counts.diagnostic },
    { id: "practice", label: "Practice", count: counts.practice },
    { id: "mock", label: "Full Mock", count: counts.mock },
  ];

  return (
    <div className="space-y-6">
      {/* Filter Tabs */}
      <div className="bg-paper border border-ink-60/20 rounded-lg p-1.5 shadow-2xs">
        <Tabs
          tabs={tabs}
          activeTab={activeFilter}
          onChange={(tabId) => setActiveFilter(tabId as FilterType)}
        />
      </div>

      {filteredTests.length === 0 ? (
        <EmptyState
          title={
            activeFilter === "all"
              ? "No test attempts on record"
              : `No ${activeFilter} tests found`
          }
          description={
            activeFilter === "all"
              ? "You have not started or completed any tests yet. Take a diagnostic assessment or practice session to build your attempt record."
              : `You have no ${activeFilter} test attempts recorded.`
          }
          actionLabel="Start a New Test"
          actionHref="/student/tests/new"
        />
      ) : (
        <Card className="p-0 overflow-hidden">
          <CardHeader className="p-5 border-b border-ink-60/10 mb-0">
            <div className="flex items-center justify-between">
              <div>
                <CardTitle className="text-base font-semibold">
                  Test History Log
                </CardTitle>
                <CardDescription>
                  Showing {filteredTests.length} {activeFilter === "all" ? "total" : activeFilter} sessions
                </CardDescription>
              </div>
              <Link href="/student/tests/new">
                <Button size="sm">New Test →</Button>
              </Link>
            </div>
          </CardHeader>
          <CardContent className="p-0">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-ink-60/20 bg-paper/60 text-ink-60 font-mono text-xs">
                    <th className="py-3 px-5 font-normal">Test Type</th>
                    <th className="py-3 px-4 font-normal">Subject / Scope</th>
                    <th className="py-3 px-4 font-normal">Questions</th>
                    <th className="py-3 px-4 font-normal">Score</th>
                    <th className="py-3 px-4 font-normal">Accuracy</th>
                    <th className="py-3 px-4 font-normal">Time Taken</th>
                    <th className="py-3 px-4 font-normal">Status</th>
                    <th className="py-3 px-4 font-normal">Date</th>
                    <th className="py-3 px-5 font-normal text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-ink-60/10">
                  {filteredTests.map((test) => {
                    const isSubmitted = test.status === "submitted";
                    const subject = (test.config?.subject as string | undefined) || "All Subjects";
                    const markingScheme = (test.config?.marking_scheme as { correct?: number } | undefined) ?? {};
                    const maxScore = test.question_count * (markingScheme.correct ?? 4);

                    return (
                      <tr
                        key={test.id}
                        className="hover:bg-ink-60/5 transition-colors"
                      >
                        <td className="py-4 px-5">
                          <div className="flex items-center gap-2">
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
                          </div>
                        </td>

                        <td className="py-4 px-4 text-xs font-medium text-ink">
                          {subject}
                        </td>

                        <td className="py-4 px-4 font-mono text-xs text-ink-60">
                          {test.question_count} Qs
                        </td>

                        <td className="py-4 px-4 font-mono text-xs">
                          {isSubmitted ? (
                            <span className="font-semibold text-ink">
                              {test.score ?? 0}
                              <span className="text-ink-60 font-normal"> / {maxScore}</span>
                            </span>
                          ) : (
                            <span className="text-ink-60">—</span>
                          )}
                        </td>

                        <td className="py-4 px-4 font-mono text-xs text-ink-60">
                          {test.accuracy_percentage !== null ? `${test.accuracy_percentage}%` : "—"}
                        </td>

                        <td className="py-4 px-4 font-mono text-xs text-ink-60 whitespace-nowrap">
                          {test.time_taken_seconds !== null ? formatDuration(test.time_taken_seconds) : "—"}
                        </td>

                        <td className="py-4 px-4">
                          <Badge tone={isSubmitted ? "helix" : "signal"}>
                            {isSubmitted ? "Submitted" : "In Progress"}
                          </Badge>
                        </td>

                        <td className="py-4 px-4 font-mono text-xs text-ink-60 whitespace-nowrap">
                          {formatDate(test.created_at)}
                        </td>

                        <td className="py-4 px-5 text-right">
                          {isSubmitted ? (
                            <div className="flex justify-end items-center gap-2">
                              <Link href={`/student/tests/${test.id}/result`}>
                                <Button variant="secondary" size="sm">
                                  View Report
                                </Button>
                              </Link>
                              <Link href={`/student/tests/${test.id}/solutions`}>
                                <Button variant="ghost" size="sm">
                                  Solutions
                                </Button>
                              </Link>
                              {test.latest_attempt_id && (
                                <DownloadReportButton
                                  accessToken={accessToken}
                                  attemptId={test.latest_attempt_id}
                                  label="PDF"
                                  variant="ghost"
                                />
                              )}
                            </div>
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
          </CardContent>
        </Card>
      )}
    </div>
  );
}
