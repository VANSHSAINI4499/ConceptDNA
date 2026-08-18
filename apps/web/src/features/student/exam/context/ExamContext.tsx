"use client";

import React, { createContext, useContext, useState } from "react";
import type { TestDetailResponse } from "@conceptdna/shared-types";

interface ExamContextType {
  test: TestDetailResponse | null;
  attemptId: string | null;
  answers: Record<string, string | null>;
  setAnswer: (questionId: string, optionId: string | null) => void;
}

const ExamContext = createContext<ExamContextType>({
  test: null,
  attemptId: null,
  answers: {},
  setAnswer: () => {},
});

export const ExamProvider: React.FC<{
  test: TestDetailResponse | null;
  attemptId: string | null;
  initialAnswers?: Record<string, string | null>;
  children: React.ReactNode;
}> = ({ test, attemptId, initialAnswers = {}, children }) => {
  const [answers, setAnswers] = useState<Record<string, string | null>>(initialAnswers);

  const setAnswer = (questionId: string, optionId: string | null) => {
    setAnswers((prev) => ({ ...prev, [questionId]: optionId }));
  };

  return (
    <ExamContext.Provider value={{ test, attemptId, answers, setAnswer }}>
      {children}
    </ExamContext.Provider>
  );
};

export const useExam = () => useContext(ExamContext);
