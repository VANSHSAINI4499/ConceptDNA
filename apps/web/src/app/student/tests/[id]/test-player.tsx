"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import Image from "next/image";
import type { TestDetailResponse } from "@conceptdna/shared-types";
import { ApiError, getAttempt, submitAnswer, submitAttempt } from "@/lib/api";
import { Card, CardHeader, CardTitle, CardContent, CardFooter } from "@/components/Card";
import Button from "@/components/Button";
import Badge from "@/components/Badge";
import Dialog from "@/components/Dialog";
import ErrorState from "@/components/ErrorState";
import QuestionContent from "@/components/content/QuestionContent";
import OptionContent from "@/components/content/OptionContent";
import StructuredQuestionContent from "@/components/content/StructuredQuestionContent";
import BookmarkButton from "@/components/BookmarkButton";

interface TestPlayerProps {
  accessToken: string;
  test: TestDetailResponse;
  attemptId: string;
  initialAnswers?: Record<string, string | null>;
  // Server-computed at page load (app/tests/service.py's
  // attempt_remaining_seconds) — null means this test has no duration
  // recorded (a test generated before Phase 7), which keeps the old
  // untimed behavior rather than being retroactively cut off.
  initialRemainingSeconds: number | null;
  // Real GET /bookmarks state fetched once at page load (see page.tsx) —
  // never assumed empty and never a frontend-only toggle.
  bookmarkedQuestionIds?: string[];
}

// How often the local countdown re-syncs against the server's own clock.
// The 1Hz visual tick between syncs is cosmetic only — this interval (plus
// the visibility/focus resync below) is what actually keeps the display
// honest after a client clock change, a throttled/background tab, or the
// device sleeping and waking; the real enforcement is server-side
// regardless (see submit_answer's AttemptExpiredError).
const SYNC_INTERVAL_MS = 20_000;

function formatTimer(seconds: number): string {
  const hrs = Math.floor(seconds / 3600);
  const mins = Math.floor((seconds % 3600) / 60);
  const secs = seconds % 60;
  if (hrs > 0) {
    return `${hrs.toString().padStart(2, "0")}:${mins
      .toString()
      .padStart(2, "0")}:${secs.toString().padStart(2, "0")}`;
  }
  return `${mins.toString().padStart(2, "0")}:${secs.toString().padStart(2, "0")}`;
}

export default function TestPlayer({
  accessToken,
  test,
  attemptId,
  initialAnswers = {},
  initialRemainingSeconds,
  bookmarkedQuestionIds = [],
}: TestPlayerProps) {
  const router = useRouter();
  const questions = test.questions;
  const hasDuration = initialRemainingSeconds !== null;
  const bookmarkedIdSet = useMemo(() => new Set(bookmarkedQuestionIds), [bookmarkedQuestionIds]);

  const [currentIndex, setCurrentIndex] = useState<number>(0);
  const [selected, setSelected] = useState<Record<string, string | null>>(initialAnswers);
  const [markedForReview, setMarkedForReview] = useState<Record<string, boolean>>({});

  const [saveStatus, setSaveStatus] = useState<"idle" | "saving" | "saved" | "error">("idle");
  const [saveError, setSaveError] = useState<string | null>(null);

  const [isSubmitModalOpen, setIsSubmitModalOpen] = useState<boolean>(false);
  const [submitting, setSubmitting] = useState<boolean>(false);
  // Separate from `saveError` (which the per-question autosave banner owns)
  // — reusing one field for both meant a failed final submit rendered under
  // an "Autosave Issue" title with a retry button that re-saved the current
  // question's answer instead of retrying the submission.
  const [submitError, setSubmitError] = useState<string | null>(null);
  // A ref, not just the `submitting` state: state updates aren't visible
  // until the next render, so two clicks landing in the same tick (a fast
  // double-click) could both read `submitting === false` and both fire a
  // submit request before the button disables. The ref is set synchronously,
  // so the second call bails out immediately regardless of render timing.
  const submitInFlight = useRef<boolean>(false);

  // --- Server-synced countdown (Phase 7 per Phase-Prompts.md) ---
  const [remainingSeconds, setRemainingSeconds] = useState<number | null>(initialRemainingSeconds);
  const [isExpired, setIsExpired] = useState<boolean>(initialRemainingSeconds === 0);

  const syncRemainingFromServer = useCallback(async () => {
    try {
      const attempt = await getAttempt(accessToken, attemptId);
      if (attempt.remaining_seconds !== null) {
        setRemainingSeconds(attempt.remaining_seconds);
      }
    } catch {
      // Transient network hiccup — keep the current local countdown
      // running; the next scheduled sync catches up, and the server
      // independently rejects any answer-save past its own real deadline
      // regardless of what this display currently shows.
    }
  }, [accessToken, attemptId]);

  // Cosmetic 1Hz tick between syncs — never the source of truth for
  // whether the attempt has actually expired (that's server-computed
  // remaining_seconds, re-fetched below and enforced on every answer save).
  useEffect(() => {
    if (!hasDuration || isExpired) return;
    const tick = setInterval(() => {
      setRemainingSeconds((prev) => (prev === null ? prev : Math.max(0, prev - 1)));
    }, 1000);
    return () => clearInterval(tick);
  }, [hasDuration, isExpired]);

  // Periodic re-sync against the server's own clock.
  useEffect(() => {
    if (!hasDuration) return;
    const interval = setInterval(syncRemainingFromServer, SYNC_INTERVAL_MS);
    return () => clearInterval(interval);
  }, [hasDuration, syncRemainingFromServer]);

  // Immediate re-sync when the tab regains focus/visibility — the case
  // that matters most (device slept and woke, or the tab was backgrounded
  // long enough for the browser to throttle/pause the 1Hz tick above).
  useEffect(() => {
    if (!hasDuration) return;
    function handleVisibility() {
      if (document.visibilityState === "visible") void syncRemainingFromServer();
    }
    document.addEventListener("visibilitychange", handleVisibility);
    window.addEventListener("focus", handleVisibility);
    return () => {
      document.removeEventListener("visibilitychange", handleVisibility);
      window.removeEventListener("focus", handleVisibility);
    };
  }, [hasDuration, syncRemainingFromServer]);

  // The single place remainingSeconds hitting 0 becomes "expired" —
  // decoupled from the tick/sync effects above so neither has to reach
  // into the other's state.
  useEffect(() => {
    if (hasDuration && remainingSeconds === 0 && !isExpired) {
      setIsExpired(true);
    }
  }, [hasDuration, remainingSeconds, isExpired]);

  const questionStartedAt = useRef<number>(0);

  useEffect(() => {
    questionStartedAt.current = Date.now();
  }, [currentIndex]);

  const currentQuestion = questions[currentIndex];
  const currentSelectedOptionId = currentQuestion ? selected[currentQuestion.id] ?? null : null;
  const isCurrentMarked = currentQuestion ? !!markedForReview[currentQuestion.id] : false;

  const answeredCount = Object.values(selected).filter((v) => v !== null && v !== undefined).length;
  const markedCount = Object.values(markedForReview).filter(Boolean).length;
  const unansweredCount = Math.max(0, questions.length - answeredCount);

  const handleToggleMarkForReview = useCallback(() => {
    if (!currentQuestion) return;
    setMarkedForReview((prev) => ({
      ...prev,
      [currentQuestion.id]: !prev[currentQuestion.id],
    }));
  }, [currentQuestion]);

  const persistAnswer = useCallback(
    async (questionId: string, optionId: string | null, answeredAtMs: number) => {
      const timeSpent = Math.max(1, Math.round((answeredAtMs - questionStartedAt.current) / 1000));
      setSaveStatus("saving");
      setSaveError(null);

      try {
        await submitAnswer(accessToken, attemptId, {
          question_id: questionId,
          selected_option_id: optionId,
          time_spent_seconds: timeSpent,
        });
        setSaveStatus("saved");
      } catch (err) {
        if (err instanceof ApiError && err.code === "attempt_expired") {
          // The server's own clock says time is up — this can happen even
          // if the local countdown hasn't visually reached zero yet (a
          // manipulated system clock, a throttled background tab, or just
          // sync lag). Treat it as the real expiry, not a generic autosave
          // failure: force the countdown to 0, which the effect above
          // turns into an auto-submit.
          setRemainingSeconds(0);
          setSaveStatus("idle");
          return;
        }
        setSaveStatus("error");
        setSaveError(err instanceof Error ? err.message : "Failed to autosave answer.");
      }
    },
    [accessToken, attemptId],
  );

  const handleSelectOption = useCallback(
    (optionId: string) => {
      if (!currentQuestion) return;
      const answeredAt = Date.now();
      const newSelection = currentSelectedOptionId === optionId ? null : optionId;
      setSelected((prev) => ({ ...prev, [currentQuestion.id]: newSelection }));
      void persistAnswer(currentQuestion.id, newSelection, answeredAt);
    },
    [currentQuestion, currentSelectedOptionId, persistAnswer],
  );

  const handleClearResponse = useCallback(() => {
    if (!currentQuestion) return;
    const answeredAt = Date.now();
    setSelected((prev) => ({ ...prev, [currentQuestion.id]: null }));
    void persistAnswer(currentQuestion.id, null, answeredAt);
  }, [currentQuestion, persistAnswer]);

  const handleRetrySave = useCallback(() => {
    if (currentQuestion) {
      const retryAt = Date.now();
      void persistAnswer(currentQuestion.id, currentSelectedOptionId, retryAt);
    }
  }, [currentQuestion, currentSelectedOptionId, persistAnswer]);

  function handleNavigate(newIndex: number) {
    if (newIndex >= 0 && newIndex < questions.length) {
      setCurrentIndex(newIndex);
    }
  }

  // Keyboard Shortcuts (Phase 3H Polish: 1-4 options, N next, P previous, M mark for review)
  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      const targetTag = (e.target as HTMLElement)?.tagName?.toLowerCase();
      if (targetTag === "input" || targetTag === "textarea" || isSubmitModalOpen) return;

      if (!currentQuestion) return;

      if (e.key === "1" && currentQuestion.options[0]) {
        handleSelectOption(currentQuestion.options[0].id);
      } else if (e.key === "2" && currentQuestion.options[1]) {
        handleSelectOption(currentQuestion.options[1].id);
      } else if (e.key === "3" && currentQuestion.options[2]) {
        handleSelectOption(currentQuestion.options[2].id);
      } else if (e.key === "4" && currentQuestion.options[3]) {
        handleSelectOption(currentQuestion.options[3].id);
      } else if (e.key === "n" || e.key === "N" || e.key === "ArrowRight") {
        if (currentIndex < questions.length - 1) {
          setCurrentIndex((prev) => prev + 1);
        }
      } else if (e.key === "p" || e.key === "P" || e.key === "ArrowLeft") {
        if (currentIndex > 0) {
          setCurrentIndex((prev) => prev - 1);
        }
      } else if (e.key === "m" || e.key === "M") {
        handleToggleMarkForReview();
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [
    currentIndex,
    currentQuestion,
    handleSelectOption,
    handleToggleMarkForReview,
    isSubmitModalOpen,
    questions.length,
  ]);

  const handleFinalSubmit = useCallback(async () => {
    if (submitInFlight.current) return;
    submitInFlight.current = true;
    setSubmitting(true);
    setSubmitError(null);
    try {
      await submitAttempt(accessToken, attemptId);
      router.push(`/student/tests/${test.id}/result`);
    } catch (err) {
      // Left open (not setIsSubmitModalOpen(false)) — the student's answers
      // are untouched and still selectable; retrying just re-runs this same
      // handler, which the backend accepts safely even if an earlier
      // attempt secretly went through (finalize_attempt is idempotent).
      // Never time-gated server-side either (see finalize_attempt's
      // docstring) — a late auto-submit here always succeeds.
      setSubmitError(
        err instanceof Error
          ? err.message
          : "Your answers were not submitted. Please try again.",
      );
      setSubmitting(false);
      submitInFlight.current = false;
    }
  }, [accessToken, attemptId, router, test.id]);

  // Auto-submit exactly when the countdown reaches zero (Phase 7 per
  // Phase-Prompts.md) — fires once, guarded by submitInFlight inside
  // handleFinalSubmit itself against overlapping with a manual submit.
  useEffect(() => {
    if (isExpired) {
      setIsSubmitModalOpen(false);
      void handleFinalSubmit();
    }
  }, [isExpired, handleFinalSubmit]);

  if (!currentQuestion) {
    return (
      <div className="p-8 text-center text-ink-60">
        No questions found for this test session.
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-paper flex flex-col justify-between select-none">
      {/* 1. Maximally Quiet Header (Design.md) */}
      <header className="border-b border-ink-60/15 bg-paper/90 sticky top-0 z-20 px-8 py-3.5 backdrop-blur-xs">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-4">
            <h1 className="font-serif text-lg font-bold tracking-tight text-ink capitalize">
              {test.test_type} Test
            </h1>
            <Badge tone="neutral">
              Question {currentIndex + 1} of {questions.length}
            </Badge>
          </div>

          <div className="flex items-center gap-6">
            {/* Autosave Indicator */}
            <div className="text-xs font-mono">
              {saveStatus === "saving" && (
                <span className="text-ink-60 animate-pulse">Saving…</span>
              )}
              {saveStatus === "saved" && (
                <span className="text-helix">● Saved</span>
              )}
              {saveStatus === "error" && (
                <span className="text-signal">✕ Save Error</span>
              )}
            </div>

            {/* Tabular Timer (Plex Mono) — server-synced countdown when this
                test has a duration; falls back to "no time limit" for a
                test generated before Phase 7 (initialRemainingSeconds === null). */}
            {hasDuration ? (
              <div
                className={`flex items-center gap-2 px-3 py-1.5 rounded border ${
                  remainingSeconds !== null && remainingSeconds <= 60
                    ? "bg-red-500/10 border-red-500/40 animate-pulse"
                    : "bg-ink/5 border-ink-60/15"
                }`}
              >
                <span className="text-xs text-ink-60 uppercase font-mono">Time Left</span>
                <span
                  className={`font-mono text-base font-semibold tabular-nums ${
                    remainingSeconds !== null && remainingSeconds <= 60 ? "text-red-600" : "text-ink"
                  }`}
                >
                  {formatTimer(remainingSeconds ?? 0)}
                </span>
              </div>
            ) : (
              <div className="flex items-center gap-2 bg-ink/5 px-3 py-1.5 rounded border border-ink-60/15">
                <span className="text-xs text-ink-60 uppercase font-mono">No Time Limit</span>
              </div>
            )}

            <Button
              variant="primary"
              size="sm"
              onClick={() => setIsSubmitModalOpen(true)}
            >
              Submit Test
            </Button>
          </div>
        </div>

        {/* Progress Bar */}
        <div className="mt-2.5 h-1 w-full bg-ink-60/10 rounded-full overflow-hidden">
          <div
            className="h-full bg-helix transition-all duration-200"
            style={{ width: `${((currentIndex + 1) / questions.length) * 100}%` }}
          />
        </div>
      </header>

      {/* 2. Main Exam Layout */}
      <div className="flex-1 max-w-7xl w-full mx-auto px-8 py-6 grid grid-cols-1 md:grid-cols-4 gap-8 items-start">
        {/* Left / Center: Question & Options View */}
        <div className="md:col-span-3 space-y-6">
          {saveError && (
            <ErrorState
              title="Autosave Issue"
              message={saveError}
              onRetry={handleRetrySave}
            />
          )}

          <Card className="p-6">
            <CardHeader className="mb-4">
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs font-semibold text-ink flex items-center gap-2">
                  QUESTION {currentIndex + 1}
                  {/* Real DB id, shown so a broken question can be looked up
                      directly at /admin/questions/<id> instead of hunting
                      for it by content — requested 2026-09-18. */}
                  <span
                    className="font-mono text-[10px] font-normal text-ink-60 select-all"
                    title="Question ID — copy to open in the admin editor"
                  >
                    {currentQuestion.id}
                  </span>
                </span>
                <div className="flex items-center gap-2">
                  {isCurrentMarked && <Badge tone="signal">Marked for Review</Badge>}
                  {currentSelectedOptionId !== null && <Badge tone="helix">Answered</Badge>}
                  <BookmarkButton
                    key={currentQuestion.id}
                    accessToken={accessToken}
                    questionId={currentQuestion.id}
                    sourceTestId={test.id}
                    initialBookmarked={bookmarkedIdSet.has(currentQuestion.id)}
                    size="sm"
                  />
                </div>
              </div>

              {/* Question Stem Text — intro_text (present only alongside
                  structured_content) replaces the full prose so the
                  match_following/assertion-reason/statement content below
                  isn't shown twice; falls back to the full stem_text
                  whenever there's no structured content to show instead. */}
              {(currentQuestion.intro_text ?? currentQuestion.stem_text) && (
                <QuestionContent
                  text={currentQuestion.intro_text ?? currentQuestion.stem_text}
                  className="mt-3 block text-base text-ink leading-relaxed font-normal whitespace-pre-line break-words"
                />
              )}
            </CardHeader>

            <CardContent className="space-y-6">
              {/* Structured content (match_following table / assertion-reason
                  block / statement list) — supplements stem_text above,
                  renders nothing when structured_content is null. */}
              <StructuredQuestionContent
                questionType={currentQuestion.question_type}
                structuredContent={currentQuestion.structured_content}
              />

              {/* Question Diagram / Image Crop */}
              {currentQuestion.image_url && (
                <div className="relative w-full aspect-[16/10] max-h-[420px] rounded border border-ink-60/20 bg-paper/60 overflow-hidden flex items-center justify-center p-2">
                  <Image
                    src={currentQuestion.image_url}
                    alt={`Question ${currentIndex + 1} diagram`}
                    fill
                    className="object-contain"
                    unoptimized
                  />
                </div>
              )}

              {/* Options List */}
              <div className="space-y-3 pt-2">
                {currentQuestion.options.map((opt, optIdx) => {
                  const isOptSelected = currentSelectedOptionId === opt.id;
                  const label = opt.label || String.fromCharCode(65 + optIdx);

                  return (
                    <div
                      key={opt.id}
                      onClick={() => handleSelectOption(opt.id)}
                      className={`flex items-start gap-4 p-4 rounded-lg border cursor-pointer transition-all ${
                        isOptSelected
                          ? "border-helix bg-helix/10 text-ink shadow-xs"
                          : "border-ink-60/20 bg-paper hover:border-ink-60/40 text-ink hover:bg-ink-60/5"
                      }`}
                    >
                      <span
                        className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full font-mono text-xs font-semibold transition-colors ${
                          isOptSelected
                            ? "bg-helix text-paper"
                            : "border border-ink-60/30 text-ink-60"
                        }`}
                      >
                        {label}
                      </span>
                      <OptionContent
                        text={opt.content}
                        imageUrl={opt.image_url}
                        className="flex-1 text-sm text-ink leading-normal pt-0.5 break-words"
                      />
                    </div>
                  );
                })}
              </div>
            </CardContent>

            {/* Question Actions Toolbar */}
            <CardFooter className="flex flex-wrap items-center justify-between gap-3 pt-5 border-t border-ink-60/15">
              <div className="flex items-center gap-2">
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={handleToggleMarkForReview}
                >
                  {isCurrentMarked ? "Unmark Review" : "Mark for Review"}
                </Button>
                {currentSelectedOptionId !== null && (
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={handleClearResponse}
                  >
                    Clear Response
                  </Button>
                )}
              </div>

              <div className="flex items-center gap-2">
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  disabled={currentIndex === 0}
                  onClick={() => handleNavigate(currentIndex - 1)}
                >
                  ← Previous
                </Button>
                {currentIndex < questions.length - 1 ? (
                  <Button
                    type="button"
                    variant="primary"
                    size="sm"
                    onClick={() => handleNavigate(currentIndex + 1)}
                  >
                    Save & Next →
                  </Button>
                ) : (
                  <Button
                    type="button"
                    variant="primary"
                    size="sm"
                    onClick={() => setIsSubmitModalOpen(true)}
                  >
                    Review & Submit →
                  </Button>
                )}
              </div>
            </CardFooter>
          </Card>
        </div>

        {/* Right Sidebar: Question Palette */}
        <div className="space-y-4">
          <Card className="p-4">
            <CardHeader className="mb-3">
              <CardTitle className="text-sm">Question Palette</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              {/* Palette Legend */}
              <div className="grid grid-cols-2 gap-2 text-[11px] text-ink-60 pb-3 border-b border-ink-60/10">
                <div className="flex items-center gap-1.5">
                  <span className="h-3 w-3 rounded bg-helix text-paper inline-block" />
                  <span>Answered ({answeredCount})</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="h-3 w-3 rounded bg-signal text-paper inline-block" />
                  <span>Review ({markedCount})</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="h-3 w-3 rounded border border-ink-60/30 inline-block" />
                  <span>Unanswered ({unansweredCount})</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="h-3 w-3 rounded border-2 border-helix inline-block" />
                  <span>Current</span>
                </div>
              </div>

              {/* Number Grid */}
              <div className="grid grid-cols-5 gap-2 max-h-[380px] overflow-y-auto pr-1">
                {questions.map((q, qIdx) => {
                  const isAns = selected[q.id] !== null && selected[q.id] !== undefined;
                  const isMarked = !!markedForReview[q.id];
                  const isCurrent = currentIndex === qIdx;

                  let colorClass = "border-ink-60/25 bg-paper text-ink-60 hover:bg-ink-60/10";
                  if (isMarked && isAns) {
                    colorClass = "bg-signal text-paper border-signal font-semibold";
                  } else if (isMarked) {
                    colorClass = "bg-signal/20 text-signal border-signal font-semibold";
                  } else if (isAns) {
                    colorClass = "bg-helix text-paper border-helix font-semibold";
                  }

                  return (
                    <button
                      key={q.id}
                      type="button"
                      onClick={() => handleNavigate(qIdx)}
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

      {/* 3. Submit Confirmation Dialog */}
      <Dialog
        isOpen={isSubmitModalOpen}
        onClose={() => setIsSubmitModalOpen(false)}
        title="Submit Test Session"
        description="Are you sure you want to end this test? Your answers will be submitted for scoring."
        primaryAction={{
          label: submitting ? "Submitting…" : submitError ? "Retry Submission" : "Confirm & Submit",
          onClick: handleFinalSubmit,
          loading: submitting,
        }}
        secondaryAction={{
          label: "Return to Test",
          onClick: () => {
            setIsSubmitModalOpen(false);
            setSubmitError(null);
          },
        }}
      >
        <div className="space-y-3 py-2 text-sm text-ink">
          {submitError && (
            <ErrorState
              title="Submission Failed"
              message={`Your answers were not submitted. ${submitError}`}
            />
          )}
          <div className="grid grid-cols-3 gap-2 text-center">
            <div className="rounded border border-helix/30 bg-helix/5 p-2">
              <div className="font-mono text-lg font-bold text-helix">{answeredCount}</div>
              <div className="text-[11px] text-ink-60">Answered</div>
            </div>
            <div className="rounded border border-signal/30 bg-signal/5 p-2">
              <div className="font-mono text-lg font-bold text-signal">{markedCount}</div>
              <div className="text-[11px] text-ink-60">Marked</div>
            </div>
            <div className="rounded border border-ink-60/20 bg-paper p-2">
              <div className="font-mono text-lg font-bold text-ink-60">{unansweredCount}</div>
              <div className="text-[11px] text-ink-60">Unanswered</div>
            </div>
          </div>
          <p className="text-xs text-ink-60 pt-2">
            Total Questions: <strong className="text-ink font-mono">{questions.length}</strong>. Once submitted, answers cannot be edited.
          </p>
        </div>
      </Dialog>
    </div>
  );
}
