"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { createTest } from "@/lib/api";
import { Card, CardHeader, CardTitle, CardDescription, CardContent, CardFooter } from "@/components/Card";
import Button from "@/components/Button";
import Badge from "@/components/Badge";
import ErrorState from "@/components/ErrorState";

interface PracticeConfigFormProps {
  accessToken: string;
}

const SUBJECTS = [
  { id: "Physics", name: "Physics", countNote: "Mechanics, Electromagnetism, Optics, Modern" },
  { id: "Chemistry", name: "Chemistry", countNote: "Physical, Inorganic, and Organic Chemistry" },
  { id: "Botany", name: "Botany (Biology)", countNote: "Plant Physiology, Genetics, Diversity" },
  { id: "Zoology", name: "Zoology (Biology)", countNote: "Human Physiology, Animal Kingdom, Evolution" },
];

const DIFFICULTY_PRESETS = [
  { id: "balanced", label: "Balanced Mix", easy: 30, medium: 50, hard: 20, desc: "30% Easy • 50% Med • 20% Hard" },
  { id: "easy", label: "Foundation", easy: 70, medium: 20, hard: 10, desc: "70% Easy • 20% Med • 10% Hard" },
  { id: "medium", label: "Standard NEET", easy: 20, medium: 60, hard: 20, desc: "20% Easy • 60% Med • 20% Hard" },
  { id: "hard", label: "Challenger", easy: 10, medium: 30, hard: 60, desc: "10% Easy • 30% Med • 60% Hard" },
  { id: "custom", label: "Custom Mix", easy: 33, medium: 34, hard: 33, desc: "Manual % adjustment" },
];

const COUNT_PRESETS = [10, 15, 20, 30, 45];

export default function PracticeConfigForm({ accessToken }: PracticeConfigFormProps) {
  const router = useRouter();

  const [subject, setSubject] = useState<string>("Physics");
  const [chapter, setChapter] = useState<string>("");
  const [topic, setTopic] = useState<string>("");

  const [count, setCount] = useState<number>(15);
  const [isCustomCount, setIsCustomCount] = useState<boolean>(false);

  const [presetId, setPresetId] = useState<string>("balanced");
  const [easyPct, setEasyPct] = useState<number>(30);
  const [mediumPct, setMediumPct] = useState<number>(50);
  const [hardPct, setHardPct] = useState<number>(20);
  // Phase 8 (phases_of_question.md): when on, no difficulty_mix is sent
  // at all — the server derives one from this student's real
  // TopicMastery for the chosen subject/topic (app/analytics/mastery.py's
  // recommend_difficulty_mix), not a fixed preset. Off by default so
  // existing manual-mix behavior is unchanged unless a student opts in.
  const [usePersonalizedDifficulty, setUsePersonalizedDifficulty] = useState<boolean>(false);

  const [creating, setCreating] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const mixTotal = easyPct + mediumPct + hardPct;
  const isMixValid = usePersonalizedDifficulty || mixTotal === 100;

  function handlePresetChange(id: string) {
    setPresetId(id);
    const found = DIFFICULTY_PRESETS.find((p) => p.id === id);
    if (found && id !== "custom") {
      setEasyPct(found.easy);
      setMediumPct(found.medium);
      setHardPct(found.hard);
    }
  }

  async function handleStartPractice(e: React.FormEvent) {
    e.preventDefault();
    if (!isMixValid) {
      setError(`Difficulty mix must total exactly 100% (currently ${mixTotal}%).`);
      return;
    }
    if (count <= 0 || count > 90) {
      setError("Question count must be between 1 and 90.");
      return;
    }

    setError(null);
    setCreating(true);

    try {
      const test = await createTest(accessToken, {
        test_type: "practice",
        config: {
          subject,
          chapter: chapter.trim() || undefined,
          topic: topic.trim() || undefined,
          count,
          // Omitted entirely when personalized — the server computes a
          // real one from this student's mastery data rather than
          // receiving a client-side guess at what that should be.
          difficulty_mix: usePersonalizedDifficulty
            ? undefined
            : {
                easy: easyPct / 100,
                medium: mediumPct / 100,
                hard: hardPct / 100,
              },
        },
      });

      router.push(`/student/tests/${test.id}`);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not generate practice test. Please check question availability."
      );
      setCreating(false);
    }
  }

  return (
    <form onSubmit={handleStartPractice} className="space-y-8">
      {error && (
        <ErrorState
          title="Practice Test Generation Failed"
          message={error}
          onRetry={() => setError(null)}
        />
      )}

      {/* 1. Subject Selection */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <CardTitle>1. Select Subject</CardTitle>
            <Badge tone="helix">Required</Badge>
          </div>
          <CardDescription>
            Questions will be drawn strictly from verified approved questions in this subject.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {SUBJECTS.map((s) => {
              const isSelected = subject === s.id;
              return (
                <div
                  key={s.id}
                  onClick={() => setSubject(s.id)}
                  className={`p-4 rounded-lg border cursor-pointer transition-all ${
                    isSelected
                      ? "border-helix bg-helix/10 text-ink shadow-xs"
                      : "border-ink-60/20 bg-paper hover:border-ink-60/40 text-ink"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-sm">{s.name}</span>
                    <input
                      type="radio"
                      name="subject"
                      value={s.id}
                      checked={isSelected}
                      onChange={() => setSubject(s.id)}
                      className="accent-helix"
                    />
                  </div>
                  <p className="mt-1 text-xs text-ink-60">{s.countNote}</p>
                </div>
              );
            })}
          </div>
        </CardContent>
      </Card>

      {/* 2. Chapter & Topic Scope (Optional) */}
      <Card>
        <CardHeader>
          <CardTitle>2. Topic & Chapter Scope (Optional)</CardTitle>
          <CardDescription>
            Leave empty to practice across the entire subject syllabus, or narrow down to specific chapters.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-ink-60 mb-1">
                Chapter Name (Optional)
              </label>
              <input
                type="text"
                value={chapter}
                onChange={(e) => setChapter(e.target.value)}
                placeholder="e.g. Thermodynamics, Optics, Genetics"
                className="w-full rounded border border-ink-60/30 bg-paper px-3 py-2 text-sm text-ink outline-none focus:border-helix"
              />
              <p className="mt-1 text-xs text-ink-60">Exact chapter filter</p>
            </div>

            <div>
              <label className="block text-xs font-medium text-ink-60 mb-1">
                Specific Topic (Optional)
              </label>
              <input
                type="text"
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                placeholder="e.g. Carnot Engine, Photoelectric Effect"
                className="w-full rounded border border-ink-60/30 bg-paper px-3 py-2 text-sm text-ink outline-none focus:border-helix"
              />
              <p className="mt-1 text-xs text-ink-60">Narrow to a specific concept</p>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* 3. Question Count */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <CardTitle>3. Question Count</CardTitle>
            <span className="font-mono text-xs text-ink-60">
              Selected: <strong className="text-ink font-semibold">{count} Questions</strong>
            </span>
          </div>
          <CardDescription>
            Choose a quick practice session length or specify a custom count.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="flex flex-wrap gap-2 mb-4">
            {COUNT_PRESETS.map((cnt) => {
              const isSelected = count === cnt && !isCustomCount;
              return (
                <button
                  key={cnt}
                  type="button"
                  onClick={() => {
                    setCount(cnt);
                    setIsCustomCount(false);
                  }}
                  className={`px-4 py-2 rounded text-xs font-mono font-medium border transition-colors ${
                    isSelected
                      ? "bg-helix text-paper border-helix"
                      : "bg-paper border-ink-60/20 text-ink hover:bg-ink-60/10"
                  }`}
                >
                  {cnt} Qs
                </button>
              );
            })}
            <button
              type="button"
              onClick={() => setIsCustomCount(true)}
              className={`px-4 py-2 rounded text-xs font-mono font-medium border transition-colors ${
                isCustomCount
                  ? "bg-helix text-paper border-helix"
                  : "bg-paper border-ink-60/20 text-ink hover:bg-ink-60/10"
              }`}
            >
              Custom
            </button>
          </div>

          {isCustomCount && (
            <div className="max-w-xs">
              <label className="block text-xs font-medium text-ink-60 mb-1">
                Custom Question Count (1–90)
              </label>
              <input
                type="number"
                min={1}
                max={90}
                value={count}
                onChange={(e) => setCount(Math.max(1, Math.min(90, Number(e.target.value))))}
                className="w-full rounded border border-ink-60/30 bg-paper px-3 py-2 text-sm text-ink outline-none focus:border-helix font-mono"
              />
            </div>
          )}
        </CardContent>
      </Card>

      {/* 4. Difficulty Mix */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <CardTitle>4. Difficulty Distribution</CardTitle>
            {!usePersonalizedDifficulty && (
              <div className="flex items-center gap-2">
                <span
                  className={`font-mono text-xs ${
                    isMixValid ? "text-helix" : "text-signal font-semibold"
                  }`}
                >
                  Total: {mixTotal}%
                </span>
                {!isMixValid && <Badge tone="signal">Must equal 100%</Badge>}
              </div>
            )}
          </div>
          <CardDescription>
            Select a target difficulty preset, manually configure the balance, or let ConceptDNA
            personalize it from your own topic mastery.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <label
            className={`flex items-start gap-3 p-3 rounded-lg border cursor-pointer transition-all ${
              usePersonalizedDifficulty
                ? "border-helix bg-helix/10 text-ink shadow-xs"
                : "border-ink-60/20 bg-paper hover:border-ink-60/40 text-ink"
            }`}
          >
            <input
              type="checkbox"
              checked={usePersonalizedDifficulty}
              onChange={(e) => setUsePersonalizedDifficulty(e.target.checked)}
              className="accent-helix mt-0.5"
            />
            <div>
              <span className="font-semibold text-sm">Personalized (Recommended)</span>
              <p className="mt-0.5 text-xs text-ink-60">
                Skips the preset below — the difficulty balance is derived from your real accuracy
                on this subject/topic. Weak topics lean easier for reinforcement; topics
                you&apos;ve already mastered lean harder instead of repeating beginner questions.
              </p>
            </div>
          </label>

          <div className={`grid grid-cols-2 md:grid-cols-5 gap-2 ${usePersonalizedDifficulty ? "opacity-40 pointer-events-none" : ""}`}>
            {DIFFICULTY_PRESETS.map((p) => {
              const isSelected = presetId === p.id;
              return (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => handlePresetChange(p.id)}
                  className={`p-3 rounded border text-left transition-colors ${
                    isSelected
                      ? "border-helix bg-helix/10 text-ink shadow-xs"
                      : "border-ink-60/20 bg-paper text-ink hover:bg-ink-60/5"
                  }`}
                >
                  <div className="font-medium text-xs text-ink">{p.label}</div>
                  <div className="text-[10px] text-ink-60 mt-1 font-mono">{p.desc}</div>
                </button>
              );
            })}
          </div>

          <div className={`grid grid-cols-3 gap-3 pt-2 ${usePersonalizedDifficulty ? "opacity-40 pointer-events-none" : ""}`}>
            <div>
              <label className="block text-xs font-mono text-ink-60 mb-1">
                Easy %
              </label>
              <input
                type="number"
                min={0}
                max={100}
                value={easyPct}
                onChange={(e) => {
                  setPresetId("custom");
                  setEasyPct(Math.max(0, Math.min(100, Number(e.target.value))));
                }}
                className="w-full rounded border border-ink-60/30 bg-paper px-3 py-1.5 text-sm font-mono text-ink outline-none focus:border-helix"
              />
            </div>
            <div>
              <label className="block text-xs font-mono text-ink-60 mb-1">
                Medium %
              </label>
              <input
                type="number"
                min={0}
                max={100}
                value={mediumPct}
                onChange={(e) => {
                  setPresetId("custom");
                  setMediumPct(Math.max(0, Math.min(100, Number(e.target.value))));
                }}
                className="w-full rounded border border-ink-60/30 bg-paper px-3 py-1.5 text-sm font-mono text-ink outline-none focus:border-helix"
              />
            </div>
            <div>
              <label className="block text-xs font-mono text-ink-60 mb-1">
                Hard %
              </label>
              <input
                type="number"
                min={0}
                max={100}
                value={hardPct}
                onChange={(e) => {
                  setPresetId("custom");
                  setHardPct(Math.max(0, Math.min(100, Number(e.target.value))));
                }}
                className="w-full rounded border border-ink-60/30 bg-paper px-3 py-1.5 text-sm font-mono text-ink outline-none focus:border-helix"
              />
            </div>
          </div>
        </CardContent>
        <CardFooter className="flex items-center justify-between">
          <div className="text-xs text-ink-60">
            Selected Subject: <strong className="text-ink">{subject}</strong> • {count} Questions
          </div>
          <Button
            type="submit"
            size="lg"
            loading={creating}
            disabled={!isMixValid || creating}
          >
            {creating ? "Generating Practice Test…" : "Launch Practice Test →"}
          </Button>
        </CardFooter>
      </Card>
    </form>
  );
}
