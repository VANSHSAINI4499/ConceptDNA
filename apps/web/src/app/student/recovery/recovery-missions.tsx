"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import type { RecoveryMission } from "@conceptdna/shared-types";
import { ApiError, createTest } from "@/lib/api";
import { Card, CardHeader, CardTitle, CardDescription, CardFooter } from "@/components/Card";
import Badge from "@/components/Badge";
import Button from "@/components/Button";
import { TargetIcon } from "@/components/Icons";

export default function RecoveryMissions({
  accessToken,
  missions,
}: {
  accessToken: string;
  missions: RecoveryMission[];
}) {
  const router = useRouter();
  const [startingKey, setStartingKey] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleStart(mission: RecoveryMission) {
    const key = `${mission.subject}-${mission.topic}`;
    setStartingKey(key);
    setError(null);
    try {
      const test = await createTest(accessToken, {
        test_type: "practice",
        config: {
          subject: mission.subject,
          topic: mission.topic,
          count: mission.suggested_count,
          difficulty_mix: mission.suggested_difficulty_mix,
        },
      });
      router.push(`/student/tests/${test.id}`);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : `Could not start practice for ${mission.topic}. There may not be enough approved questions on this topic yet.`,
      );
      setStartingKey(null);
    }
  }

  return (
    <div>
      {error && <p className="mb-4 text-sm text-signal">{error}</p>}
      <div className="space-y-4">
        {missions.map((m) => {
          const key = `${m.subject}-${m.topic}`;
          return (
            <Card key={key}>
              <div className="flex items-start justify-between gap-4 flex-wrap">
                <CardHeader className="mb-0">
                  <div className="flex items-center gap-2">
                    <div className="flex h-8 w-8 items-center justify-center rounded-full bg-signal/10 text-signal shrink-0">
                      <TargetIcon size={16} />
                    </div>
                    <div>
                      <CardTitle className="text-sm">{m.topic}</CardTitle>
                      <CardDescription>{m.subject}</CardDescription>
                    </div>
                  </div>
                </CardHeader>
                <Badge tone="signal" size="xs">
                  Needs recovery
                </Badge>
              </div>

              <p className="text-xs text-ink-60 leading-relaxed">{m.reason}</p>

              <CardFooter>
                <span className="text-[11px] text-ink-60 font-mono">
                  {m.suggested_count} question{m.suggested_count === 1 ? "" : "s"} ·{" "}
                  {Object.keys(m.suggested_difficulty_mix)[0] ?? "mixed"} difficulty
                </span>
                <Button
                  size="sm"
                  onClick={() => handleStart(m)}
                  loading={startingKey === key}
                  disabled={startingKey !== null}
                >
                  Start Practice →
                </Button>
              </CardFooter>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
