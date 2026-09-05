"use client";

import { useEffect, useState } from "react";
import type { TemplateAnalyticsItem, TestTemplateResponse } from "@conceptdna/shared-types";
import { ApiError, getTemplateAnalytics } from "@/lib/api";
import { Card, CardHeader, CardTitle } from "@/components/Card";
import Select from "@/components/Select";
import StatCard from "@/components/StatCard";

export default function TestAnalyticsClient({
  accessToken,
  templates,
  initialTemplateId,
}: {
  accessToken: string;
  templates: TestTemplateResponse[];
  initialTemplateId: string | null;
}) {
  const [templateId, setTemplateId] = useState(initialTemplateId ?? templates[0]?.id ?? "");
  const [data, setData] = useState<TemplateAnalyticsItem | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!templateId) return;
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setLoading(true);
    setError(null);
    getTemplateAnalytics(accessToken, templateId)
      .then(setData)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Could not load analytics."))
      .finally(() => setLoading(false));
  }, [accessToken, templateId]);

  if (templates.length === 0) {
    return <p className="text-sm text-ink-60">No published tests yet — publish one from Test Library first.</p>;
  }

  return (
    <div>
      <Select
        options={templates.map((t) => ({ value: t.id, label: t.name }))}
        value={templateId}
        onChange={(e) => setTemplateId(e.target.value)}
        className="max-w-sm"
      />

      {loading && <p className="mt-6 text-sm text-ink-60">Loading…</p>}
      {error && <p className="mt-6 text-sm text-signal">{error}</p>}

      {data && !loading && (
        <div className="mt-6 space-y-6">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-5">
            <StatCard label="Attempts" value={data.attempt_count} tone="rank" />
            <StatCard label="Submitted" value={data.submitted_count} tone="helix" />
            <StatCard
              label="Average Score"
              value={data.average_score !== null ? Math.round(data.average_score) : "—"}
              tone="helix"
            />
            <StatCard label="Chapters Covered" value={Object.keys(data.chapter_accuracy).length} tone="rank" />
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <Card>
              <CardHeader>
                <CardTitle as="h3" className="text-base">
                  Toppers
                </CardTitle>
              </CardHeader>
              {data.top_scores.length === 0 ? (
                <p className="text-sm text-ink-60">No submissions yet.</p>
              ) : (
                <ul className="space-y-2">
                  {data.top_scores.map((s, i) => (
                    <li key={i} className="flex items-center justify-between text-sm">
                      <span className="text-ink-60">
                        #{i + 1} {s.student_name}
                      </span>
                      <span className="font-mono text-helix font-semibold">{Math.round(s.score)}</span>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
            <Card>
              <CardHeader>
                <CardTitle as="h3" className="text-base">
                  Chapter-wise Accuracy
                </CardTitle>
              </CardHeader>
              {Object.keys(data.chapter_accuracy).length === 0 ? (
                <p className="text-sm text-ink-60">No answers submitted yet.</p>
              ) : (
                <ul className="space-y-2">
                  {Object.entries(data.chapter_accuracy)
                    .sort((a, b) => a[1] - b[1])
                    .map(([chapter, accuracy]) => (
                      <li key={chapter} className="flex items-center justify-between text-sm">
                        <span className="text-ink-60">{chapter}</span>
                        <span className="font-mono text-ink">{Math.round(accuracy * 100)}%</span>
                      </li>
                    ))}
                </ul>
              )}
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
