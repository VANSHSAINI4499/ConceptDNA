import { formatTestDateShort, formatTestDateTime } from "@/lib/formatDateTime";
import type { PracticeAttempt, MockAttempt, ProgressData } from "./types";

// Every ordering in this feature goes through this — never array order —
// per the product requirement that trend points reflect the real
// submission timestamp, not incidental fetch/DB order.
export function byChronological<T extends { submitted_at: string }>(items: T[]): T[] {
  return [...items].sort((a, b) => new Date(a.submitted_at).getTime() - new Date(b.submitted_at).getTime());
}

export function subjectLabel(subject: string | null): string {
  return subject ?? "All Subjects";
}

export function testDisplayName(item: { test_type: string; subject: string | null }): string {
  if (item.test_type === "practice") return `${subjectLabel(item.subject)} Practice`;
  if (item.test_type === "mock") return "Full Mock Test";
  return "Diagnostic Assessment";
}

// Thin re-exports over the one canonical, timezone-explicit formatter
// (lib/formatDateTime.ts) — kept under these names since practice-view.tsx/
// mock-view.tsx/diagnostic-view.tsx already import them, but there is only
// one real implementation now, not a parallel copy.
export const formatDateShort = formatTestDateShort;
export const formatDateLong = formatTestDateTime;

export function round1(value: number): number {
  return Math.round(value * 10) / 10;
}

// Average seconds spent per question in the test (not just the attempted
// ones) — real, derived from two already-persisted fields
// (time_spent_seconds, question_count), never a separate invented metric.
export function avgSecondsPerQuestion(item: { time_spent_seconds: number; question_count: number }): number | null {
  if (item.question_count <= 0) return null;
  return item.time_spent_seconds / item.question_count;
}

export interface PracticeStats {
  current: number | null;
  previous: number | null;
  changeVsPrevious: number | null;
  improvementSinceFirst: number | null;
  best: number | null;
  attemptCount: number;
  avgTimePerQuestion: number | null;
}

// All fields here are None/null unless directly computable from real
// attempts — no fabricated baselines for a student with 0 or 1 attempt.
export function computePracticeStats(chronological: PracticeAttempt[]): PracticeStats {
  const withAccuracy = chronological.filter((p) => p.accuracy_percentage !== null);
  const n = withAccuracy.length;
  const current = n > 0 ? withAccuracy[n - 1].accuracy_percentage : null;
  const previous = n > 1 ? withAccuracy[n - 2].accuracy_percentage : null;
  const first = n > 0 ? withAccuracy[0].accuracy_percentage : null;

  const times = withAccuracy.map(avgSecondsPerQuestion).filter((t): t is number => t !== null);

  return {
    current,
    previous,
    changeVsPrevious: current !== null && previous !== null ? round1(current - previous) : null,
    improvementSinceFirst: current !== null && first !== null && n > 1 ? round1(current - first) : null,
    best: n > 0 ? Math.max(...(withAccuracy.map((p) => p.accuracy_percentage) as number[])) : null,
    attemptCount: n,
    avgTimePerQuestion: times.length > 0 ? times.reduce((a, b) => a + b, 0) / times.length : null,
  };
}

export interface MockStats {
  currentAccuracy: number | null;
  previousAccuracy: number | null;
  changeVsPrevious: number | null;
  currentScore: number | null;
  attemptCount: number;
}

// Every insight here is a direct read of real, already-computed numbers —
// no invented metrics, and nothing is shown unless every value it depends
// on actually exists. Capped at 3 so this stays a compact card, not a
// second report.
export function computeInsights(data: ProgressData): string[] {
  const insights: string[] = [];
  const practice = byChronological(data.practice).filter((p) => p.accuracy_percentage !== null);
  const mock = byChronological(data.mock);

  if (practice.length >= 2) {
    const first = practice[0].accuracy_percentage as number;
    const last = practice[practice.length - 1].accuracy_percentage as number;
    const delta = round1(last - first);
    if (delta !== 0) {
      insights.push(
        `Your practice accuracy ${delta > 0 ? "improved" : "declined"} by ${Math.abs(delta)}% over your last ${practice.length} practice attempts.`,
      );
    }

    const times = practice.map(avgSecondsPerQuestion);
    const firstTime = times[0];
    const lastTime = times[times.length - 1];
    if (delta > 0 && firstTime !== null && lastTime !== null && lastTime > firstTime) {
      insights.push("Accuracy improved, but your average time per question increased.");
    }
  }

  if (mock.length >= 1 && practice.length >= 1) {
    const latestMockAccuracy = mock[mock.length - 1].accuracy_percentage;
    const latestPracticeAccuracy = practice[practice.length - 1].accuracy_percentage as number;
    if (latestMockAccuracy !== null) {
      const delta = round1(latestMockAccuracy - latestPracticeAccuracy);
      if (Math.abs(delta) >= 1) {
        insights.push(
          `Your Mock performance is ${delta < 0 ? "below" : "above"} your Practice performance by ${Math.abs(delta)}%.`,
        );
      }
    }
  }

  return insights.slice(0, 3);
}

export function computeMockStats(chronological: MockAttempt[]): MockStats {
  const n = chronological.length;
  const current = n > 0 ? chronological[n - 1] : null;
  const previous = n > 1 ? chronological[n - 2] : null;

  return {
    currentAccuracy: current?.accuracy_percentage ?? null,
    previousAccuracy: previous?.accuracy_percentage ?? null,
    changeVsPrevious:
      current?.accuracy_percentage != null && previous?.accuracy_percentage != null
        ? round1(current.accuracy_percentage - previous.accuracy_percentage)
        : null,
    currentScore: current?.score ?? null,
    attemptCount: n,
  };
}
