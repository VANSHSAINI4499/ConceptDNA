"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import type { MilestoneProgressItem } from "@conceptdna/shared-types";
import { ApiError, startMilestone } from "@/lib/api";
import { Card, CardHeader, CardTitle, CardDescription, CardFooter } from "@/components/Card";
import Badge from "@/components/Badge";
import Button from "@/components/Button";
import { TrophyIcon, LockIcon } from "@/components/Icons";
import { formatTestDateTime } from "@/lib/formatDateTime";

interface AchievementsClientProps {
  accessToken: string;
  items: MilestoneProgressItem[];
}

const STATUS_BADGE: Record<MilestoneProgressItem["status"], { label: string; tone: "helix" | "signal" | "rank" | "neutral" }> = {
  cleared: { label: "CLEARED", tone: "helix" },
  not_cleared: { label: "NOT CLEARED", tone: "signal" },
  available: { label: "AVAILABLE", tone: "rank" },
  locked: { label: "LOCKED", tone: "neutral" },
};

export default function AchievementsClient({ accessToken, items }: AchievementsClientProps) {
  const router = useRouter();
  const [startingSeq, setStartingSeq] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleStart(sequenceOrder: number) {
    setError(null);
    setStartingSeq(sequenceOrder);
    try {
      const result = await startMilestone(accessToken, sequenceOrder);
      router.push(`/student/tests/${result.test_id}/instructions`);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : `Could not start Milestone ${sequenceOrder}. Please try again.`,
      );
      setStartingSeq(null);
    }
  }

  return (
    <div className="space-y-4">
      {error && <p className="text-sm text-signal">{error}</p>}
      {items.map((item, index) => {
        const badge = STATUS_BADGE[item.status];
        const predecessor = index > 0 ? items[index - 1] : null;

        return (
          <Card key={item.sequence_order} className={item.status === "locked" ? "opacity-70" : undefined}>
            <div className="flex items-start justify-between gap-4 flex-wrap">
              <CardHeader className="mb-0">
                <div className="flex items-center gap-3">
                  <div
                    className={`flex h-9 w-9 items-center justify-center rounded-full shrink-0 ${
                      item.status === "cleared" ? "bg-helix/10 text-helix" : "bg-ink-60/10 text-ink-60"
                    }`}
                  >
                    {item.status === "locked" ? <LockIcon size={16} /> : <TrophyIcon size={16} />}
                  </div>
                  <div>
                    <CardTitle className="text-sm">
                      Milestone {item.sequence_order} — {item.name}
                    </CardTitle>
                    <CardDescription>
                      {item.status === "cleared" &&
                        `${item.best_score} / ${item.total_marks} — Completed ${
                          item.completed_at ? formatTestDateTime(item.completed_at) : ""
                        }`}
                      {item.status === "not_cleared" &&
                        `${item.best_score} / ${item.total_marks} — ${item.attempts} attempt${item.attempts === 1 ? "" : "s"}, needs ${item.pass_threshold}+ to clear`}
                      {item.status === "available" &&
                        (predecessor
                          ? `Unlocked — Milestone ${predecessor.sequence_order} cleared. Needs ${item.pass_threshold}/${item.total_marks} to clear.`
                          : `Ready to start. Needs ${item.pass_threshold}/${item.total_marks} to clear.`)}
                      {item.status === "locked" &&
                        predecessor &&
                        `Requires Milestone ${predecessor.sequence_order} ≥ ${predecessor.pass_threshold}/${predecessor.total_marks}`}
                    </CardDescription>
                  </div>
                </div>
              </CardHeader>
              <Badge tone={badge.tone}>{badge.label}</Badge>
            </div>

            {item.status !== "locked" && (
              <CardFooter className="justify-end">
                {item.status === "cleared" && item.best_attempt_test_id ? (
                  <Link href={`/student/tests/${item.best_attempt_test_id}/result`}>
                    <Button variant="secondary" size="sm">View Report</Button>
                  </Link>
                ) : (
                  <Button
                    size="sm"
                    onClick={() => handleStart(item.sequence_order)}
                    loading={startingSeq === item.sequence_order}
                    disabled={startingSeq !== null}
                  >
                    {item.status === "not_cleared" ? "Retry Milestone →" : "Start Milestone →"}
                  </Button>
                )}
              </CardFooter>
            )}
          </Card>
        );
      })}
    </div>
  );
}
