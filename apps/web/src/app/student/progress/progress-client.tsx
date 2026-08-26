"use client";

import { useState } from "react";
import Tabs from "@/components/Tabs";
import type { ProgressData } from "./types";
import OverviewView from "./overview-view";
import PracticeView from "./practice-view";
import MockView from "./mock-view";
import DiagnosticView from "./diagnostic-view";

type AssessmentTab = "overview" | "diagnostic" | "practice" | "mock";

interface ProgressClientProps {
  data: ProgressData;
}

// Assessment type is the primary filter (Overview/Diagnostic/Practice/Mock)
// — each has its own dataset and its own chart(s); none of them are ever
// combined into one mixed trend (see progress-utils.ts's per-type stats
// and page.tsx's grouping). A subject filter exists only inside the
// Practice tab, where subject is a real, meaningful dimension (Mock and
// Diagnostic tests always span all subjects in one attempt, so a subject
// filter there would just be a second, redundant "All Subjects" control).
export default function ProgressClient({ data }: ProgressClientProps) {
  const [activeTab, setActiveTab] = useState<AssessmentTab>("overview");

  const tabs = [
    { id: "overview", label: "Overview" },
    { id: "diagnostic", label: "Diagnostic", count: data.diagnostic.length },
    { id: "practice", label: "Practice", count: data.practice.length },
    { id: "mock", label: "Mock", count: data.mock.length },
  ];

  return (
    <div className="space-y-6">
      <div className="bg-paper border border-ink-60/20 rounded-lg p-1.5 shadow-2xs overflow-x-auto">
        <Tabs tabs={tabs} activeTab={activeTab} onChange={(id) => setActiveTab(id as AssessmentTab)} />
      </div>

      {activeTab === "overview" && <OverviewView data={data} onSelectTab={setActiveTab} />}
      {activeTab === "practice" && <PracticeView attempts={data.practice} />}
      {activeTab === "mock" && <MockView attempts={data.mock} />}
      {activeTab === "diagnostic" && <DiagnosticView attempts={data.diagnostic} />}
    </div>
  );
}
