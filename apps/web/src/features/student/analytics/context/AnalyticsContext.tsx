"use client";

import React, { createContext, useContext } from "react";
import type { StudentAnalyticsResponse } from "@conceptdna/shared-types";

interface AnalyticsContextType {
  analytics: StudentAnalyticsResponse | null;
}

const AnalyticsContext = createContext<AnalyticsContextType>({
  analytics: null,
});

export const AnalyticsProvider: React.FC<{
  analytics: StudentAnalyticsResponse | null;
  children: React.ReactNode;
}> = ({ analytics, children }) => {
  return (
    <AnalyticsContext.Provider value={{ analytics }}>
      {children}
    </AnalyticsContext.Provider>
  );
};

export const useAnalytics = () => useContext(AnalyticsContext);
