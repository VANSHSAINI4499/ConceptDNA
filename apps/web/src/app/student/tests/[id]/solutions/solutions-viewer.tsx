"use client";

import { useMemo, useState } from "react";
import Image from "next/image";
import type { AttemptDetailResponse, TestDetailResponse } from "@conceptdna/shared-types";
import { Card, CardHeader, CardTitle, CardContent, CardFooter } from "@/components/Card";
import Button from "@/components/Button";
import Badge from "@/components/Badge";
import Tabs from "@/components/Tabs";
import EmptyState from "@/components/EmptyState";
import QuestionContent from "@/components/content/QuestionContent";
import OptionContent from "@/components/content/OptionContent";
import StructuredQuestionContent from "@/components/content/StructuredQuestionContent";
import SolutionContent from "@/components/content/SolutionContent";
import FinalAnswer from "@/components/content/FinalAnswer";
import BookmarkButton from "@/components/BookmarkButton";

interface SolutionsViewerProps {
  accessToken: string;
  test: TestDetailResponse;
  attempt: AttemptDetailResponse;
  // Real GET /bookmarks state fetched once at page load (see page.tsx) —
  // never assumed empty and never a frontend-only toggle.
  bookmarkedQuestionIds?: string[];
}

type FilterType = "all" | "correct" | "incorrect" | "unanswered";

const QUESTION_TYPE_LABELS: Record<string, string> = {
  single_correct: "Single Choice MCQ",
  assertion_reason: "Assertion & Reason",
  statement_pair: "Statement Pair",
  match_following: "Match the Columns",
  multi_statement_count: "Multi-Statement",
  multi_part_numerical: "Numerical Value",
  image_dependent: "Diagram-Dependent",
};

export default function SolutionsViewer({
  accessToken,
  test,
  attempt,
  bookmarkedQuestionIds = [],
}: SolutionsViewerProps) {
  const questions = test.questions;
  const bookmarkedIdSet = useMemo(() => new Set(bookmarkedQuestionIds), [bookmarkedQuestionIds]);
  const [activeFilter, setActiveFilter] = useState<FilterType>("all");

  const answersMap = useMemo(() => {
    return (attempt.answers || []).reduce<
      Record<
        string,
        {
          selected_option_id: string | null;
          is_correct: boolean | null;
          time_spent_seconds: number | null;
        }
      >
    >((acc, a) => {
      acc[a.question_id] = {
        selected_option_id: a.selected_option_id,
        is_correct: a.is_correct,
        time_spent_seconds: a.time_spent_seconds,
      };
      return acc;
    }, {});
  }, [attempt.answers]);

  const stats = useMemo(() => {
    const correct = questions.filter((q) => answersMap[q.id]?.is_correct === true).length;
    const incorrect = questions.filter((q) => answersMap[q.id]?.is_correct === false).length;
    const unanswered = Math.max(0, questions.length - correct - incorrect);
    return { correct, incorrect, unanswered };
  }, [questions, answersMap]);

  const filteredQuestions = useMemo(() => {
    return questions.filter((q) => {
      const ans = answersMap[q.id];
      if (activeFilter === "correct") return ans?.is_correct === true;
      if (activeFilter === "incorrect") return ans?.is_correct === false;
      if (activeFilter === "unanswered") return !ans || ans.selected_option_id === null;
      return true;
    });
  }, [questions, answersMap, activeFilter]);

  const [currentIndex, setCurrentIndex] = useState<number>(0);

  // If filter changes and index is out of bounds, adjust to 0
  const activeQuestion = filteredQuestions[currentIndex] ?? filteredQuestions[0];
  const activeOriginalIndex = activeQuestion
    ? questions.findIndex((q) => q.id === activeQuestion.id)
    : 0;

  const correctOption = activeQuestion?.options.find((o) => o.is_correct) ?? null;

  const currentAnswer = activeQuestion ? answersMap[activeQuestion.id] : undefined;
  const isCorrect = currentAnswer?.is_correct === true;
  const isWrong = currentAnswer?.is_correct === false;
  const isUnattempted = !currentAnswer || currentAnswer.selected_option_id === null;

  const tabs = [
    { id: "all", label: "All Questions", count: questions.length },
    { id: "correct", label: "Correct", count: stats.correct },
    { id: "incorrect", label: "Incorrect", count: stats.incorrect },
    { id: "unanswered", label: "Unanswered", count: stats.unanswered },
  ];

  return (
    <div className="space-y-6">
      {/* Filter Tabs */}
      <div className="bg-paper border border-ink-60/20 rounded-lg p-1.5 shadow-2xs">
        <Tabs
          tabs={tabs}
          activeTab={activeFilter}
          onChange={(tabId) => {
            setActiveFilter(tabId as FilterType);
            setCurrentIndex(0);
          }}
        />
      </div>

      {filteredQuestions.length === 0 ? (
        <EmptyState
          title={`No ${activeFilter} questions found`}
          description={`There are zero questions matching the "${activeFilter}" filter in this test session.`}
          actionLabel="View All Questions"
          onAction={() => {
            setActiveFilter("all");
            setCurrentIndex(0);
          }}
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-4 gap-6 items-start">
          {/* Main Question & Solution Card */}
          <div className="md:col-span-3 space-y-6">
            <Card className="p-6">
              <CardHeader className="mb-4">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <span className="font-mono text-xs font-semibold text-ink">
                      QUESTION {activeOriginalIndex + 1} OF {questions.length}
                    </span>
                    <Badge tone="neutral">
                      {QUESTION_TYPE_LABELS[activeQuestion.question_type] || "Multiple Choice"}
                    </Badge>
                    {/* Real DB id, shown so a broken question can be looked
                        up directly at /admin/questions/<id> — requested
                        2026-09-18. */}
                    <span
                      className="font-mono text-[10px] font-normal text-ink-60 select-all"
                      title="Question ID — copy to open in the admin editor"
                    >
                      {activeQuestion.id}
                    </span>
                  </div>

                  <div className="flex items-center gap-2">
                    {isCorrect && <Badge tone="helix">Correct (+4)</Badge>}
                    {isWrong && <Badge tone="signal">Incorrect (-1)</Badge>}
                    {isUnattempted && <Badge tone="neutral">Unattempted (0)</Badge>}
                    {currentAnswer?.time_spent_seconds ? (
                      <span className="font-mono text-xs text-ink-60 bg-ink-60/10 px-2 py-0.5 rounded">
                        ⏱ {currentAnswer.time_spent_seconds}s
                      </span>
                    ) : null}
                    <BookmarkButton
                      key={activeQuestion.id}
                      accessToken={accessToken}
                      questionId={activeQuestion.id}
                      sourceTestId={test.id}
                      initialBookmarked={bookmarkedIdSet.has(activeQuestion.id)}
                      size="sm"
                    />
                  </div>
                </div>

                {/* Stem Text — intro_text (present only alongside
                    structured_content) replaces the full prose so the
                    content below isn't shown twice. */}
                {(activeQuestion.intro_text ?? activeQuestion.stem_text) && (
                  <QuestionContent
                    text={activeQuestion.intro_text ?? activeQuestion.stem_text}
                    className="mt-3 block text-base text-ink leading-relaxed font-normal whitespace-pre-line break-words"
                  />
                )}
              </CardHeader>

              <CardContent className="space-y-6">
                {/* Structured content (match_following table / assertion-reason
                    block / statement list) — supplements stem_text above,
                    renders nothing when structured_content is null. */}
                <StructuredQuestionContent
                  questionType={activeQuestion.question_type}
                  structuredContent={activeQuestion.structured_content}
                />

                {/* Diagram / Image Crop */}
                {activeQuestion.image_url && (
                  <div className="relative w-full aspect-[16/10] max-h-[420px] rounded border border-ink-60/20 bg-paper/60 overflow-hidden flex items-center justify-center p-2">
                    <Image
                      src={activeQuestion.image_url}
                      alt={`Question ${activeOriginalIndex + 1} diagram`}
                      fill
                      className="object-contain"
                      unoptimized
                    />
                  </div>
                )}

                {/* Options List */}
                <div className="space-y-3 pt-2">
                  {activeQuestion.options.map((opt, optIdx) => {
                    const isSelectedByUser = currentAnswer?.selected_option_id === opt.id;
                    const isTheCorrectOption = opt.is_correct === true;
                    const label = opt.label || String.fromCharCode(65 + optIdx);

                    let optionBorderClass = "border-ink-60/20 bg-paper text-ink";
                    let badgeLabel: string | null = null;
                    let badgeTone: "helix" | "signal" = "helix";

                    if (isSelectedByUser && isCorrect) {
                      optionBorderClass = "border-helix bg-helix/10 text-ink shadow-xs";
                      badgeLabel = "Your Answer (Correct)";
                      badgeTone = "helix";
                    } else if (isSelectedByUser && isWrong) {
                      optionBorderClass = "border-signal bg-signal/10 text-ink shadow-xs";
                      badgeLabel = "Your Answer (Incorrect)";
                      badgeTone = "signal";
                    } else if (isTheCorrectOption) {
                      // Not the student's own pick, but the actual answer key —
                      // always shown, whether the student got it wrong or
                      // skipped the question entirely.
                      optionBorderClass = "border-helix bg-helix/10 text-ink shadow-xs";
                      badgeLabel = "Correct Answer";
                      badgeTone = "helix";
                    }

                    return (
                      <div
                        key={opt.id}
                        className={`flex items-start gap-4 p-4 rounded-lg border transition-all ${optionBorderClass}`}
                      >
                        <span
                          className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full font-mono text-xs font-semibold ${
                            isSelectedByUser || isTheCorrectOption
                              ? badgeTone === "helix"
                                ? "bg-helix text-paper"
                                : "bg-signal text-paper"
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

                        {badgeLabel && (
                          <span
                            className={`text-xs font-mono font-medium px-2 py-0.5 rounded ${
                              badgeTone === "helix"
                                ? "bg-helix/20 text-helix"
                                : "bg-signal/20 text-signal"
                            }`}
                          >
                            {badgeLabel}
                          </span>
                        )}
                      </div>
                    );
                  })}
                </div>

                {/* Step-by-Step Solution Block */}
                <div className="rounded-lg border border-ink-60/20 bg-paper p-5 mt-6 space-y-4">
                  <div className="flex items-center gap-2">
                    <span className="font-serif text-sm font-semibold text-ink">
                      Step-by-Step Solution
                    </span>
                    <Badge tone="helix">Verified Key</Badge>
                  </div>
                  <div className="font-sans">
                    {activeQuestion.explanation ? (
                      <SolutionContent text={activeQuestion.explanation} />
                    ) : isCorrect ? (
                      <p className="text-sm text-ink">
                        You selected the correct answer. The conceptual derivation and option selection align with the NEET curriculum.
                      </p>
                    ) : isWrong ? (
                      <p className="text-sm text-ink">
                        Review the formula, units, and conditions in the question stem to identify the step where the calculation diverged.
                      </p>
                    ) : (
                      <p className="text-sm text-ink">
                        This question was not attempted during the test session.
                      </p>
                    )}
                  </div>
                  {correctOption && (
                    <FinalAnswer label={correctOption.label} content={correctOption.content} />
                  )}
                </div>
              </CardContent>

              {/* Navigation Footer */}
              <CardFooter className="flex justify-between pt-5 border-t border-ink-60/15">
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={currentIndex === 0}
                  onClick={() => setCurrentIndex((prev) => Math.max(0, prev - 1))}
                >
                  ← Previous Question
                </Button>

                <div className="text-xs font-mono text-ink-60 self-center">
                  Question {currentIndex + 1} of {filteredQuestions.length} ({activeFilter})
                </div>

                <Button
                  variant="secondary"
                  size="sm"
                  disabled={currentIndex === filteredQuestions.length - 1}
                  onClick={() =>
                    setCurrentIndex((prev) => Math.min(filteredQuestions.length - 1, prev + 1))
                  }
                >
                  Next Question →
                </Button>
              </CardFooter>
            </Card>
          </div>

          {/* Right Sidebar: Filtered Palette */}
          <div className="space-y-4">
            <Card className="p-4">
              <CardHeader className="mb-3">
                <div className="flex items-center justify-between">
                  <CardTitle className="text-sm">Question Navigator</CardTitle>
                  <span className="font-mono text-xs text-ink-60 capitalize">
                    {activeFilter}
                  </span>
                </div>
              </CardHeader>
              <CardContent>
                <div className="grid grid-cols-5 gap-2 max-h-[420px] overflow-y-auto pr-1">
                  {questions.map((q, originalIdx) => {
                    const ans = answersMap[q.id];
                    const qCorrect = ans?.is_correct === true;
                    const qWrong = ans?.is_correct === false;

                    const isFilteredIn = filteredQuestions.some((fq) => fq.id === q.id);
                    const isCur = activeQuestion && activeQuestion.id === q.id;

                    let colorClass = "border-ink-60/20 bg-paper text-ink-60";
                    if (qCorrect) {
                      colorClass = "bg-helix text-paper border-helix font-semibold";
                    } else if (qWrong) {
                      colorClass = "bg-signal text-paper border-signal font-semibold";
                    }

                    if (!isFilteredIn) {
                      colorClass += " opacity-25 hover:opacity-100";
                    }

                    return (
                      <button
                        key={q.id}
                        type="button"
                        onClick={() => {
                          const targetIdx = filteredQuestions.findIndex((fq) => fq.id === q.id);
                          if (targetIdx !== -1) {
                            setCurrentIndex(targetIdx);
                          } else {
                            // If question is not in active filter, switch filter to All
                            setActiveFilter("all");
                            const allIdx = questions.findIndex((aq) => aq.id === q.id);
                            setCurrentIndex(Math.max(0, allIdx));
                          }
                        }}
                        className={`h-9 w-full rounded font-mono text-xs border flex items-center justify-center transition-all ${colorClass} ${
                          isCur ? "ring-2 ring-helix ring-offset-2 font-bold scale-105" : ""
                        }`}
                      >
                        {originalIdx + 1}
                      </button>
                    );
                  })}
                </div>
              </CardContent>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
