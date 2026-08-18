"use client";

import React, { createContext, useContext, useState } from "react";

interface PracticeContextType {
  selectedSubject: string;
  setSelectedSubject: (subject: string) => void;
  questionCount: number;
  setQuestionCount: (count: number) => void;
}

const PracticeContext = createContext<PracticeContextType>({
  selectedSubject: "Physics",
  setSelectedSubject: () => {},
  questionCount: 45,
  setQuestionCount: () => {},
});

export const PracticeProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [selectedSubject, setSelectedSubject] = useState<string>("Physics");
  const [questionCount, setQuestionCount] = useState<number>(45);

  return (
    <PracticeContext.Provider
      value={{ selectedSubject, setSelectedSubject, questionCount, setQuestionCount }}
    >
      {children}
    </PracticeContext.Provider>
  );
};

export const usePractice = () => useContext(PracticeContext);
