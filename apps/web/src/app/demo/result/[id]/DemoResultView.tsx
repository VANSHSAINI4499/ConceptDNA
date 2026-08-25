"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Card } from "@/components/Card";
import Button from "@/components/Button";
import Progress from "@/components/Progress";
import type { DemoSubjectBreakdownItem } from "@conceptdna/shared-types";

// Simple requestAnimationFrame count-up — no animation library needed for
// one number ticking from 0 to a target over ~1.2s, eased out.
function useCountUp(target: number, active: boolean, durationMs = 1200): number {
  const [value, setValue] = useState(0);
  useEffect(() => {
    if (!active) return;
    let frame: number;
    const start = performance.now();
    function tick(now: number) {
      const t = Math.min(1, (now - start) / durationMs);
      const eased = 1 - Math.pow(1 - t, 3);
      setValue(Math.round(eased * target));
      if (t < 1) frame = requestAnimationFrame(tick);
    }
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active, target, durationMs]);
  return value;
}

export interface DemoResultViewProps {
  name: string;
  score: number;
  accuracy: number;
  correct: number;
  wrong: number;
  unattempted: number;
  totalQuestions: number;
  subjectBreakdown: DemoSubjectBreakdownItem[];
}

export default function DemoResultView({
  name,
  score,
  accuracy,
  correct,
  wrong,
  unattempted,
  totalQuestions,
  subjectBreakdown,
}: DemoResultViewProps) {
  const [revealed, setRevealed] = useState(false);
  useEffect(() => {
    const t = setTimeout(() => setRevealed(true), 150);
    return () => clearTimeout(t);
  }, []);

  const maxScore = totalQuestions * 4;
  const animatedScore = useCountUp(Math.max(0, score), revealed);
  const animatedAccuracy = useCountUp(accuracy, revealed);
  const firstName = name.trim().split(/\s+/)[0] || name;

  return (
    <div className="min-h-screen bg-paper flex items-center justify-center p-6">
      <div className="max-w-2xl w-full">
        <div className="text-center mb-6">
          <span
            className={`inline-flex h-16 w-16 items-center justify-center rounded-full text-white text-2xl font-bold transition-all duration-700 ${
              revealed ? "scale-100 opacity-100" : "scale-50 opacity-0"
            }`}
            style={{ background: "var(--gradient-brand)" }}
          >
            ✓
          </span>
          <h1 className="font-serif text-2xl font-bold text-ink mt-4">
            Great job, {firstName}! Here&apos;s your performance report.
          </h1>
          <p className="mt-1 text-sm text-ink-60">This was just a sample — real students get this instantly after every test.</p>
        </div>

        <Card className="p-6 mb-6">
          <div className="text-center">
            <span className="text-xs font-mono uppercase tracking-wider text-ink-60">Score</span>
            <div className="mt-2 font-mono text-6xl font-bold tabular-nums text-ink">
              {animatedScore}
              <span className="text-xl text-ink-60 font-normal"> / {maxScore}</span>
            </div>
            <p className="mt-1 text-xs text-ink-60 font-mono">NEET Scheme (+4 / -1)</p>
          </div>
          <div className="mt-6">
            <Progress
              value={revealed ? accuracy : 0}
              tone="helix"
              size="lg"
              label="Accuracy"
              showValue={false}
            />
            <div className="mt-1 text-right font-mono text-sm font-semibold text-helix tabular-nums">
              {animatedAccuracy}%
            </div>
          </div>
        </Card>

        <div className="grid grid-cols-3 gap-4 mb-6">
          <Card className="p-4 text-center">
            <div className="font-mono text-2xl font-bold text-helix">{correct}</div>
            <div className="text-[11px] text-ink-60 mt-1">Correct</div>
          </Card>
          <Card className="p-4 text-center">
            <div className="font-mono text-2xl font-bold text-signal">{wrong}</div>
            <div className="text-[11px] text-ink-60 mt-1">Incorrect</div>
          </Card>
          <Card className="p-4 text-center">
            <div className="font-mono text-2xl font-bold text-ink-60">{unattempted}</div>
            <div className="text-[11px] text-ink-60 mt-1">Unattempted</div>
          </Card>
        </div>

        <Card className="p-6 mb-6">
          <span className="text-sm font-serif font-semibold text-ink">Subject Breakdown</span>
          <div className="mt-4 space-y-4">
            {subjectBreakdown.map((s) => {
              const pct = s.total > 0 ? Math.round((s.correct / s.total) * 100) : 0;
              return (
                <div key={s.subject}>
                  <div className="flex items-center justify-between text-xs mb-1">
                    <span className="text-ink font-medium">{s.subject}</span>
                    <span className="text-ink-60 font-mono">
                      {s.correct}/{s.total}
                    </span>
                  </div>
                  <Progress value={revealed ? pct : 0} tone="helix" size="sm" showValue={false} />
                </div>
              );
            })}
          </div>
        </Card>

        <Card className="p-6 text-center">
          <h3 className="font-serif text-lg font-semibold text-ink">This was just a sample.</h3>
          <p className="mt-1 text-sm text-ink-60">
            Sign up to get your full Learning DNA profile, AI-diagnosed weak topics, and a real predicted AIR — from
            your very first diagnostic test.
          </p>
          <div className="mt-4 flex items-center justify-center gap-3">
            <Link href="/signup">
              <Button variant="primary" size="md">
                Create Free Account →
              </Button>
            </Link>
            <Link href="/">
              <Button variant="secondary" size="md">
                Back to Home
              </Button>
            </Link>
          </div>
        </Card>
      </div>
    </div>
  );
}
