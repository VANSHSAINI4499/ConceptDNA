"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { Card, CardHeader, CardContent, CardFooter } from "@/components/Card";
import Button from "@/components/Button";
import Badge from "@/components/Badge";
import Progress from "@/components/Progress";
import QuestionContent from "@/components/content/QuestionContent";
import OptionContent from "@/components/content/OptionContent";
import { DEMO_QUESTIONS, DEMO_TIME_LIMIT_SECONDS, type DemoQuestion } from "@/data/demoQuestions";

type Phase = "intro" | "test" | "result";

const SUBJECTS = ["Physics", "Chemistry", "Botany", "Zoology"] as const;

function formatTimer(totalSeconds: number): string {
  const s = Math.max(0, totalSeconds);
  const mins = Math.floor(s / 60);
  const secs = s % 60;
  return `${mins.toString().padStart(2, "0")}:${secs.toString().padStart(2, "0")}`;
}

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

export default function DemoTestClient() {
  const [phase, setPhase] = useState<Phase>("intro");
  const [currentIndex, setCurrentIndex] = useState(0);
  const [selected, setSelected] = useState<Record<string, string | null>>({});
  const [secondsLeft, setSecondsLeft] = useState(DEMO_TIME_LIMIT_SECONDS);
  const submittedRef = useRef(false);

  const questions = DEMO_QUESTIONS;
  const currentQuestion: DemoQuestion | undefined = questions[currentIndex];
  const currentSelectedLabel = currentQuestion ? selected[currentQuestion.id] ?? null : null;
  const answeredCount = Object.values(selected).filter((v) => v).length;

  // Countdown — ticks only during the "test" phase, auto-submits at zero.
  useEffect(() => {
    if (phase !== "test") return;
    const timer = setInterval(() => {
      setSecondsLeft((prev) => {
        if (prev <= 1) {
          clearInterval(timer);
          if (!submittedRef.current) {
            submittedRef.current = true;
            setPhase("result");
          }
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => clearInterval(timer);
  }, [phase]);

  function handleStart() {
    setPhase("test");
  }

  function handleSelect(label: string) {
    if (!currentQuestion) return;
    setSelected((prev) => ({
      ...prev,
      [currentQuestion.id]: prev[currentQuestion.id] === label ? null : label,
    }));
  }

  function handleSubmit() {
    if (submittedRef.current) return;
    submittedRef.current = true;
    setPhase("result");
  }

  const scoring = useMemo(() => {
    let correct = 0;
    let wrong = 0;
    const perSubject: Record<string, { correct: number; total: number }> = {};
    for (const s of SUBJECTS) perSubject[s] = { correct: 0, total: 0 };

    for (const q of questions) {
      perSubject[q.subject].total += 1;
      const answer = selected[q.id];
      if (!answer) continue;
      const correctOption = q.options.find((o) => o.is_correct);
      if (answer === correctOption?.label) {
        correct += 1;
        perSubject[q.subject].correct += 1;
      } else {
        wrong += 1;
      }
    }
    const unattempted = questions.length - correct - wrong;
    const score = correct * 4 - wrong * 1;
    const attempted = correct + wrong;
    const accuracy = attempted > 0 ? Math.round((correct / attempted) * 1000) / 10 : 0;
    return { correct, wrong, unattempted, score, accuracy, perSubject };
  }, [questions, selected]);

  if (phase === "intro") {
    return <DemoIntro onStart={handleStart} />;
  }

  if (phase === "result") {
    return <DemoResult scoring={scoring} totalQuestions={questions.length} />;
  }

  if (!currentQuestion) return null;

  return (
    <div className="min-h-screen bg-paper flex flex-col justify-between select-none">
      <header className="border-b border-ink-60/15 bg-paper/90 sticky top-0 z-20 px-8 py-3.5 backdrop-blur-xs">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-4">
            <span
              className="h-7 w-7 rounded-md flex items-center justify-center text-white text-xs font-bold"
              style={{ background: "var(--gradient-brand)" }}
            >
              C
            </span>
            <h1 className="font-serif text-lg font-bold tracking-tight text-ink">Demo Test</h1>
            <Badge tone="neutral">
              Question {currentIndex + 1} of {questions.length}
            </Badge>
            <Badge tone="helix">{currentQuestion.subject}</Badge>
          </div>

          <div className="flex items-center gap-6">
            <div
              className={`flex items-center gap-2 px-3 py-1.5 rounded border ${
                secondsLeft <= 60
                  ? "bg-red-500/10 border-red-500/40 animate-pulse"
                  : "bg-ink/5 border-ink-60/15"
              }`}
            >
              <span className="text-xs text-ink-60 uppercase font-mono">Time Left</span>
              <span
                className={`font-mono text-base font-semibold tabular-nums ${
                  secondsLeft <= 60 ? "text-red-600" : "text-ink"
                }`}
              >
                {formatTimer(secondsLeft)}
              </span>
            </div>

            <Button variant="primary" size="sm" onClick={handleSubmit}>
              Submit Test
            </Button>
          </div>
        </div>

        <div className="mt-2.5 h-1 w-full bg-ink-60/10 rounded-full overflow-hidden">
          <div
            className="h-full bg-helix transition-all duration-200"
            style={{ width: `${((currentIndex + 1) / questions.length) * 100}%` }}
          />
        </div>
      </header>

      <div className="flex-1 max-w-7xl w-full mx-auto px-8 py-6 grid grid-cols-1 md:grid-cols-4 gap-8 items-start">
        <div className="md:col-span-3 space-y-6">
          <Card className="p-6">
            <CardHeader className="mb-4">
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs font-semibold text-ink">QUESTION {currentIndex + 1}</span>
                {currentSelectedLabel !== null && <Badge tone="helix">Answered</Badge>}
              </div>
              <QuestionContent
                text={currentQuestion.stem_text}
                className="mt-3 block text-base text-ink leading-relaxed font-normal whitespace-pre-line break-words"
              />
            </CardHeader>

            <CardContent className="space-y-3 pt-2">
              {currentQuestion.options.map((opt) => {
                const isSelected = currentSelectedLabel === opt.label;
                return (
                  <div
                    key={opt.label}
                    onClick={() => handleSelect(opt.label)}
                    className={`flex items-start gap-4 p-4 rounded-lg border cursor-pointer transition-all ${
                      isSelected
                        ? "border-helix bg-helix/10 text-ink shadow-xs"
                        : "border-ink-60/20 bg-paper hover:border-ink-60/40 text-ink hover:bg-ink-60/5"
                    }`}
                  >
                    <span
                      className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full font-mono text-xs font-semibold transition-colors ${
                        isSelected ? "bg-helix text-paper" : "border border-ink-60/30 text-ink-60"
                      }`}
                    >
                      {opt.label}
                    </span>
                    <OptionContent
                      text={opt.content}
                      imageUrl={null}
                      className="flex-1 text-sm text-ink leading-normal pt-0.5 break-words"
                    />
                  </div>
                );
              })}
            </CardContent>

            <CardFooter className="flex flex-wrap items-center justify-between gap-3 pt-5 border-t border-ink-60/15">
              <Button
                type="button"
                variant="secondary"
                size="sm"
                disabled={currentIndex === 0}
                onClick={() => setCurrentIndex((i) => Math.max(0, i - 1))}
              >
                ← Previous
              </Button>
              {currentIndex < questions.length - 1 ? (
                <Button type="button" variant="primary" size="sm" onClick={() => setCurrentIndex((i) => i + 1)}>
                  Save & Next →
                </Button>
              ) : (
                <Button type="button" variant="primary" size="sm" onClick={handleSubmit}>
                  Review & Submit →
                </Button>
              )}
            </CardFooter>
          </Card>
        </div>

        <div className="space-y-4">
          <Card className="p-4">
            <CardHeader className="mb-3">
              <span className="text-sm font-serif font-semibold text-ink">Question Palette</span>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-2 gap-2 text-[11px] text-ink-60 pb-3 border-b border-ink-60/10">
                <div className="flex items-center gap-1.5">
                  <span className="h-3 w-3 rounded bg-helix inline-block" />
                  <span>Answered ({answeredCount})</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="h-3 w-3 rounded border border-ink-60/30 inline-block" />
                  <span>Unanswered ({questions.length - answeredCount})</span>
                </div>
              </div>
              <div className="grid grid-cols-5 gap-2 max-h-[380px] overflow-y-auto pr-1">
                {questions.map((q, qIdx) => {
                  const isAns = !!selected[q.id];
                  const isCurrent = currentIndex === qIdx;
                  let colorClass = "border-ink-60/25 bg-paper text-ink-60 hover:bg-ink-60/10";
                  if (isAns) colorClass = "bg-helix text-paper border-helix font-semibold";
                  return (
                    <button
                      key={q.id}
                      type="button"
                      onClick={() => setCurrentIndex(qIdx)}
                      className={`h-9 w-full rounded font-mono text-xs border flex items-center justify-center transition-all ${colorClass} ${
                        isCurrent ? "ring-2 ring-helix ring-offset-2 font-bold scale-105" : ""
                      }`}
                    >
                      {qIdx + 1}
                    </button>
                  );
                })}
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}

function DemoIntro({ onStart }: { onStart: () => void }) {
  return (
    <div className="min-h-screen bg-paper flex items-center justify-center p-6">
      <Card className="max-w-lg w-full p-8 text-center">
        <span
          className="mx-auto h-12 w-12 rounded-xl flex items-center justify-center text-white text-lg font-bold mb-6"
          style={{ background: "var(--gradient-brand)" }}
        >
          C
        </span>
        <h1 className="font-serif text-2xl font-bold text-ink">Try a real ConceptDNA test</h1>
        <p className="mt-2 text-sm text-ink-60 leading-relaxed">
          20 verified NEET questions across Physics, Chemistry, Botany and Zoology — the same test-taking
          experience every ConceptDNA student uses. No signup required.
        </p>

        <div className="mt-6 grid grid-cols-3 gap-3 text-center">
          <div className="rounded-lg border border-ink-60/15 p-3">
            <div className="font-mono text-lg font-bold text-ink">20</div>
            <div className="text-[11px] text-ink-60">Questions</div>
          </div>
          <div className="rounded-lg border border-ink-60/15 p-3">
            <div className="font-mono text-lg font-bold text-ink">20:00</div>
            <div className="text-[11px] text-ink-60">Time Limit</div>
          </div>
          <div className="rounded-lg border border-ink-60/15 p-3">
            <div className="font-mono text-lg font-bold text-ink">4</div>
            <div className="text-[11px] text-ink-60">Subjects</div>
          </div>
        </div>

        <Button variant="primary" size="lg" fullWidth className="mt-8" onClick={onStart}>
          Start Demo Test →
        </Button>
        <Link href="/" className="mt-4 inline-block text-xs text-ink-60 hover:text-ink transition-colors">
          ← Back to home
        </Link>
      </Card>
    </div>
  );
}

interface ScoringResult {
  correct: number;
  wrong: number;
  unattempted: number;
  score: number;
  accuracy: number;
  perSubject: Record<string, { correct: number; total: number }>;
}

function DemoResult({ scoring, totalQuestions }: { scoring: ScoringResult; totalQuestions: number }) {
  const [revealed, setRevealed] = useState(false);
  useEffect(() => {
    const t = setTimeout(() => setRevealed(true), 150);
    return () => clearTimeout(t);
  }, []);

  const maxScore = totalQuestions * 4;
  const animatedScore = useCountUp(Math.max(0, scoring.score), revealed);
  const animatedAccuracy = useCountUp(scoring.accuracy, revealed);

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
          <h1 className="font-serif text-2xl font-bold text-ink mt-4">Demo Test Complete</h1>
          <p className="mt-1 text-sm text-ink-60">Here&apos;s how you did — real students get this instantly, plus a full diagnosis of what to fix next.</p>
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
              value={revealed ? scoring.accuracy : 0}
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
            <div className="font-mono text-2xl font-bold text-helix">{scoring.correct}</div>
            <div className="text-[11px] text-ink-60 mt-1">Correct</div>
          </Card>
          <Card className="p-4 text-center">
            <div className="font-mono text-2xl font-bold text-signal">{scoring.wrong}</div>
            <div className="text-[11px] text-ink-60 mt-1">Incorrect</div>
          </Card>
          <Card className="p-4 text-center">
            <div className="font-mono text-2xl font-bold text-ink-60">{scoring.unattempted}</div>
            <div className="text-[11px] text-ink-60 mt-1">Unattempted</div>
          </Card>
        </div>

        <Card className="p-6 mb-6">
          <span className="text-sm font-serif font-semibold text-ink">Subject Breakdown</span>
          <div className="mt-4 space-y-4">
            {SUBJECTS.map((subject) => {
              const s = scoring.perSubject[subject];
              const pct = s.total > 0 ? Math.round((s.correct / s.total) * 100) : 0;
              return (
                <div key={subject}>
                  <div className="flex items-center justify-between text-xs mb-1">
                    <span className="text-ink font-medium">{subject}</span>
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
