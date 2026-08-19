"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { createTest } from "@/lib/api";
import { Card, CardHeader, CardTitle, CardDescription, CardContent, CardFooter } from "@/components/Card";
import Button from "@/components/Button";
import Badge from "@/components/Badge";
import ErrorState from "@/components/ErrorState";

interface NewTestFormProps {
  accessToken: string;
}

export default function NewTestForm({ accessToken }: NewTestFormProps) {
  const router = useRouter();
  const [testType, setTestType] = useState<"diagnostic" | "practice" | "mock">("diagnostic");
  const [creating, setCreating] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  async function handleStartTest() {
    setError(null);
    setCreating(true);

    try {
      if (testType === "practice") {
        router.push("/student/practice");
        return;
      }

      const test = await createTest(accessToken, {
        test_type: testType,
      });

      router.push(`/student/tests/${test.id}/instructions`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not generate test.");
      setCreating(false);
    }
  }

  return (
    <div className="space-y-6">
      {error && (
        <ErrorState
          title="Test Generation Failed"
          message={error}
          onRetry={() => setError(null)}
        />
      )}

      <Card>
        <CardHeader>
          <CardTitle>Select Test Format</CardTitle>
          <CardDescription>
            Choose the examination structure you wish to take.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {/* Diagnostic Option */}
          <div
            onClick={() => setTestType("diagnostic")}
            className={`p-4 rounded-lg border cursor-pointer transition-all ${
              testType === "diagnostic"
                ? "border-helix bg-helix/10 text-ink shadow-xs"
                : "border-ink-60/20 bg-paper text-ink hover:border-ink-60/40"
            }`}
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="font-semibold text-sm">Diagnostic Assessment</span>
                <Badge tone="helix">Recommended</Badge>
              </div>
              <input
                type="radio"
                name="testType"
                value="diagnostic"
                checked={testType === "diagnostic"}
                onChange={() => setTestType("diagnostic")}
                className="accent-helix"
              />
            </div>
            <p className="mt-1 text-xs text-ink-60 leading-relaxed">
              40 questions across Physics, Chemistry, Botany, and Zoology (10 per subject) to establish your baseline topic mastery.
            </p>
          </div>

          {/* Practice Option */}
          <div
            onClick={() => setTestType("practice")}
            className={`p-4 rounded-lg border cursor-pointer transition-all ${
              testType === "practice"
                ? "border-helix bg-helix/10 text-ink shadow-xs"
                : "border-ink-60/20 bg-paper text-ink hover:border-ink-60/40"
            }`}
          >
            <div className="flex items-center justify-between">
              <span className="font-semibold text-sm">Custom Practice Session</span>
              <input
                type="radio"
                name="testType"
                value="practice"
                checked={testType === "practice"}
                onChange={() => setTestType("practice")}
                className="accent-helix"
              />
            </div>
            <p className="mt-1 text-xs text-ink-60 leading-relaxed">
              Select specific subjects, chapters, topics, difficulty distribution, and custom question counts.
            </p>
          </div>

          {/* Full Mock Option */}
          <div
            onClick={() => setTestType("mock")}
            className={`p-4 rounded-lg border cursor-pointer transition-all ${
              testType === "mock"
                ? "border-helix bg-helix/10 text-ink shadow-xs"
                : "border-ink-60/20 bg-paper text-ink hover:border-ink-60/40"
            }`}
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="font-semibold text-sm">Full NEET Mock Examination</span>
                <Badge tone="neutral">180 Questions • 720 Marks</Badge>
              </div>
              <input
                type="radio"
                name="testType"
                value="mock"
                checked={testType === "mock"}
                onChange={() => setTestType("mock")}
                className="accent-helix"
              />
            </div>
            <p className="mt-1 text-xs text-ink-60 leading-relaxed">
              Real NEET simulation with 45 questions per subject (Physics, Chemistry, Botany, Zoology) and strict 200-minute exam timer.
            </p>
          </div>
        </CardContent>
        <CardFooter className="flex items-center justify-between">
          <Link href="/student/tests">
            <Button variant="secondary" size="sm">Cancel</Button>
          </Link>
          <Button
            size="md"
            onClick={handleStartTest}
            loading={creating}
            disabled={creating}
          >
            {testType === "practice" ? "Configure Practice →" : "Generate & Launch Test →"}
          </Button>
        </CardFooter>
      </Card>
    </div>
  );
}
