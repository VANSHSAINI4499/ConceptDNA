import { requireAdmin } from "@/lib/require-admin";
import { getChapterCoverage, listQuestionAnalytics } from "@/lib/api";
import PageHeader from "@/components/admin/PageHeader";
import { Card, CardHeader, CardTitle, CardDescription } from "@/components/Card";
import Badge from "@/components/Badge";

export default async function QuestionAnalyticsPage() {
  const { accessToken } = await requireAdmin();
  const [analytics, coverage] = await Promise.all([
    listQuestionAnalytics(accessToken, { page_size: 50 }),
    getChapterCoverage(accessToken),
  ]);
  const gaps = coverage.filter((c) => c.is_gap);

  return (
    <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-12">
      <PageHeader
        title="Question Analytics"
        subtitle="Per-question accuracy and difficulty calibration across every test, computed from real submitted attempts."
      />

      {gaps.length > 0 && (
        <Card className="mt-8">
          <CardHeader>
            <CardTitle as="h3" className="text-base">
              Coverage Gaps
            </CardTitle>
            <CardDescription>Chapters with fewer than 5 approved questions.</CardDescription>
          </CardHeader>
          <ul className="space-y-2">
            {gaps.map((g) => (
              <li key={g.chapter_id} className="flex items-center justify-between text-sm">
                <span className="text-ink">
                  {g.chapter_name} {g.subject_name && <span className="text-ink-60">({g.subject_name})</span>}
                </span>
                <Badge tone="signal">{g.approved_question_count} approved</Badge>
              </li>
            ))}
          </ul>
        </Card>
      )}

      <Card className="mt-6" padding="none">
        <div className="px-6 pt-6 pb-4">
          <h3 className="font-serif text-base font-semibold text-ink">Per-Question Stats</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-ink-60/15 text-ink-60 font-mono text-xs">
                <th className="py-2 px-6 font-normal">Question</th>
                <th className="py-2 font-normal">Subject / Chapter</th>
                <th className="py-2 font-normal">Difficulty</th>
                <th className="py-2 font-normal">Served</th>
                <th className="py-2 font-normal">Accuracy</th>
                <th className="py-2 font-normal">Avg. Time</th>
                <th className="py-2 px-6 font-normal">Discrimination</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-ink-60/10">
              {analytics.items.length === 0 && (
                <tr>
                  <td colSpan={7} className="py-6 px-6 text-ink-60">
                    No approved questions yet.
                  </td>
                </tr>
              )}
              {analytics.items.map((item) => (
                <tr key={item.id}>
                  <td className="py-3 px-6 max-w-xs truncate text-ink" title={item.stem_text ?? undefined}>
                    {item.stem_text ?? "—"}
                  </td>
                  <td className="py-3 text-ink-60">
                    {item.subject ?? "—"}
                    {item.chapter && <div>{item.chapter}</div>}
                  </td>
                  <td className="py-3 text-ink-60">{item.difficulty ?? "—"}</td>
                  <td className="py-3 font-mono text-ink-60">{item.times_served}</td>
                  <td className="py-3 font-mono text-ink">
                    {item.accuracy !== null ? `${Math.round(item.accuracy * 100)}%` : "—"}
                  </td>
                  <td className="py-3 font-mono text-ink-60">
                    {item.average_time_seconds !== null ? `${Math.round(item.average_time_seconds)}s` : "—"}
                  </td>
                  <td className="py-3 px-6 font-mono text-ink-60">
                    {item.discrimination !== null ? item.discrimination.toFixed(2) : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </main>
  );
}
