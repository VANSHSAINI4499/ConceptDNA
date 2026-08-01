"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { createTest } from "@/lib/api";
import Button from "@/components/Button";

const SUBJECTS = ["Physics", "Chemistry", "Botany", "Zoology"];

export default function TestSetup({ accessToken }: { accessToken: string }) {
  const router = useRouter();
  const [starting, setStarting] = useState<"diagnostic" | "practice" | "mock" | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [subject, setSubject] = useState(SUBJECTS[0]);
  const [chapter, setChapter] = useState("");
  const [topic, setTopic] = useState("");
  const [count, setCount] = useState(20);
  const [easyPct, setEasyPct] = useState(30);
  const [mediumPct, setMediumPct] = useState(50);
  const [hardPct, setHardPct] = useState(20);

  const mixTotal = easyPct + mediumPct + hardPct;

  async function start(testType: "diagnostic" | "practice" | "mock") {
    setError(null);
    setStarting(testType);
    try {
      const test = await createTest(accessToken, {
        test_type: testType,
        config:
          testType === "practice"
            ? {
                subject,
                chapter: chapter || undefined,
                topic: topic || undefined,
                count,
                difficulty_mix: { easy: easyPct / 100, medium: mediumPct / 100, hard: hardPct / 100 },
              }
            : undefined,
      });
      router.push(`/tests/${test.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start the test.");
    } finally {
      setStarting(null);
    }
  }

  return (
    <div className="space-y-10">
      <section className="rounded border border-ink-60/20 p-4">
        <h2 className="font-serif text-lg">Diagnostic Test</h2>
        <p className="mt-1 text-sm text-ink-60">
          A broad, fixed-format check across all four subjects — the right place to start.
        </p>
        <Button className="mt-4" onClick={() => start("diagnostic")} loading={starting === "diagnostic"}>
          Start Diagnostic Test
        </Button>
      </section>

      <section className="rounded border border-ink-60/20 p-4">
        <h2 className="font-serif text-lg">Practice Test</h2>
        <p className="mt-1 text-sm text-ink-60">Choose a subject, chapter, count, and difficulty mix.</p>

        <div className="mt-4 grid grid-cols-2 gap-3">
          <label className="block text-sm text-ink-60">
            Subject
            <select
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              className="mt-1 w-full rounded border border-ink-60/30 bg-paper px-3 py-2 text-sm text-ink outline-none focus:border-helix"
            >
              {SUBJECTS.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </label>
          <label className="block text-sm text-ink-60">
            Questions
            <input
              type="number"
              min={1}
              max={180}
              value={count}
              onChange={(e) => setCount(Number(e.target.value))}
              className="mt-1 w-full rounded border border-ink-60/30 bg-paper px-3 py-2 text-sm text-ink outline-none focus:border-helix"
            />
          </label>
          <label className="block text-sm text-ink-60">
            Chapter (optional)
            <input
              value={chapter}
              onChange={(e) => setChapter(e.target.value)}
              className="mt-1 w-full rounded border border-ink-60/30 bg-paper px-3 py-2 text-sm text-ink outline-none focus:border-helix"
            />
          </label>
          <label className="block text-sm text-ink-60">
            Topic (optional)
            <input
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              className="mt-1 w-full rounded border border-ink-60/30 bg-paper px-3 py-2 text-sm text-ink outline-none focus:border-helix"
            />
          </label>
        </div>

        <div className="mt-4">
          <span className="text-sm text-ink-60">
            Difficulty mix {mixTotal !== 100 && <span className="text-signal">(must total 100%, currently {mixTotal}%)</span>}
          </span>
          <div className="mt-2 grid grid-cols-3 gap-3">
            <label className="block text-xs text-ink-60">
              Easy %
              <input
                type="number"
                min={0}
                max={100}
                value={easyPct}
                onChange={(e) => setEasyPct(Number(e.target.value))}
                className="mt-1 w-full rounded border border-ink-60/30 bg-paper px-3 py-2 text-sm text-ink outline-none focus:border-helix"
              />
            </label>
            <label className="block text-xs text-ink-60">
              Medium %
              <input
                type="number"
                min={0}
                max={100}
                value={mediumPct}
                onChange={(e) => setMediumPct(Number(e.target.value))}
                className="mt-1 w-full rounded border border-ink-60/30 bg-paper px-3 py-2 text-sm text-ink outline-none focus:border-helix"
              />
            </label>
            <label className="block text-xs text-ink-60">
              Hard %
              <input
                type="number"
                min={0}
                max={100}
                value={hardPct}
                onChange={(e) => setHardPct(Number(e.target.value))}
                className="mt-1 w-full rounded border border-ink-60/30 bg-paper px-3 py-2 text-sm text-ink outline-none focus:border-helix"
              />
            </label>
          </div>
        </div>

        <Button
          className="mt-4"
          onClick={() => start("practice")}
          loading={starting === "practice"}
          disabled={mixTotal !== 100}
        >
          Generate Practice Test
        </Button>
      </section>

      <section className="rounded border border-ink-60/20 p-4">
        <h2 className="font-serif text-lg">Mock Test</h2>
        <p className="mt-1 text-sm text-ink-60">
          Full NEET format — 180 questions, 45 per subject, +4/−1 marking.
        </p>
        <Button className="mt-4" onClick={() => start("mock")} loading={starting === "mock"}>
          Start Mock Test
        </Button>
      </section>

      {error && <p className="text-sm text-signal">{error}</p>}
    </div>
  );
}
