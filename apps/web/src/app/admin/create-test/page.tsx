"use client";

import { useState } from "react";
import { Card, CardHeader, CardTitle, CardDescription } from "@/components/Card";
import Button from "@/components/Button";
import { Checkbox } from "@/components/forms/FormControls";

const SUBJECTS = ["Physics", "Chemistry", "Botany", "Zoology"];
const TEST_TYPES = [
  { id: "diagnostic", label: "Diagnostic Test" },
  { id: "practice", label: "Practice Test" },
  { id: "mock", label: "Mock Test" },
];

export default function CreateTestPage() {
  const [testType, setTestType] = useState("mock");
  const [subjects, setSubjects] = useState<string[]>(SUBJECTS);
  const [questionCount, setQuestionCount] = useState(180);
  const [duration, setDuration] = useState(200);

  function toggleSubject(s: string) {
    setSubjects((prev) => (prev.includes(s) ? prev.filter((x) => x !== s) : [...prev, s]));
  }

  return (
    <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-12">
      <h1 className="font-serif text-xl text-ink">Create Test</h1>
      <p className="mt-1 text-sm text-ink-60">Compose a test from the approved question bank.</p>

      <div className="mt-8 space-y-6">
        <Card>
          <CardHeader>
            <CardTitle as="h3" className="text-base">Test Details</CardTitle>
          </CardHeader>
          <label className="block mb-4">
            <span className="text-sm text-ink-60">Test Name</span>
            <input
              placeholder="e.g. NEET Full Test #06"
              className="mt-1 w-full rounded-md border border-ink-60/20 bg-paper px-3 py-2.5 text-sm text-ink outline-none focus:border-helix focus:ring-2 focus:ring-helix/20"
            />
          </label>
          <span className="text-sm text-ink-60">Test Type</span>
          <div className="flex gap-2 mt-1.5">
            {TEST_TYPES.map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setTestType(t.id)}
                className={`px-3.5 py-2 rounded-md text-xs font-medium border transition-colors ${
                  testType === t.id
                    ? "bg-helix text-paper border-helix"
                    : "border-ink-60/20 text-ink-60 hover:text-ink"
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle as="h3" className="text-base">Subjects</CardTitle>
            <CardDescription>Which subjects should this test draw questions from?</CardDescription>
          </CardHeader>
          <div className="grid grid-cols-2 gap-3">
            {SUBJECTS.map((s) => (
              <Checkbox key={s} label={s} checked={subjects.includes(s)} onChange={() => toggleSubject(s)} />
            ))}
          </div>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle as="h3" className="text-base">Composition</CardTitle>
          </CardHeader>
          <div className="grid grid-cols-2 gap-4">
            <label className="block">
              <span className="text-sm text-ink-60">Question Count</span>
              <input
                type="number"
                value={questionCount}
                onChange={(e) => setQuestionCount(Number(e.target.value))}
                className="mt-1 w-full rounded-md border border-ink-60/20 bg-paper px-3 py-2.5 text-sm text-ink font-mono outline-none focus:border-helix focus:ring-2 focus:ring-helix/20"
              />
            </label>
            <label className="block">
              <span className="text-sm text-ink-60">Duration (minutes)</span>
              <input
                type="number"
                value={duration}
                onChange={(e) => setDuration(Number(e.target.value))}
                className="mt-1 w-full rounded-md border border-ink-60/20 bg-paper px-3 py-2.5 text-sm text-ink font-mono outline-none focus:border-helix focus:ring-2 focus:ring-helix/20"
              />
            </label>
          </div>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle as="h3" className="text-base">Scheduling</CardTitle>
          </CardHeader>
          <label className="block">
            <span className="text-sm text-ink-60">Available From</span>
            <input
              type="datetime-local"
              className="mt-1 w-full rounded-md border border-ink-60/20 bg-paper px-3 py-2.5 text-sm text-ink outline-none focus:border-helix focus:ring-2 focus:ring-helix/20"
            />
          </label>
        </Card>

        <div className="flex justify-end gap-3">
          <Button variant="secondary">Save as Draft</Button>
          <Button>Publish Test →</Button>
        </div>
      </div>
    </main>
  );
}
