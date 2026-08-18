import { Card, CardHeader, CardTitle } from "@/components/Card";
import Badge from "@/components/Badge";
import MetricChart from "@/components/MetricChart";

const TOP_PERFORMERS = [
  { name: "Priya S.", score: 655 },
  { name: "Ananya R.", score: 612 },
  { name: "Meera N.", score: 588 },
];

const BOTTOM_PERFORMERS = [
  { name: "Vikram T.", score: 310 },
  { name: "Rohan K.", score: 441 },
];

const QUESTION_ACCURACY = [
  { id: "Q1", subject: "Physics", accuracy: 91, difficulty: "easy" },
  { id: "Q47", subject: "Chemistry", accuracy: 62, difficulty: "medium" },
  { id: "Q88", subject: "Botany", accuracy: 34, difficulty: "hard" },
  { id: "Q112", subject: "Zoology", accuracy: 58, difficulty: "medium" },
];

const DIFFICULTY_TONE = { easy: "helix", medium: "signal", hard: "rank" } as const;

export default function AdminAnalyticsPage() {
  return (
    <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-12">
      <h1 className="font-serif text-xl text-ink">Test &amp; Question Analytics</h1>
      <p className="mt-1 text-sm text-ink-60">
        NEET Full Test #04 — score distribution and per-question accuracy. Preview data.
      </p>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mt-8">
        <MetricChart
          title="Score Distribution"
          data={[
            { label: "0-200", value: 8 },
            { label: "200-400", value: 22 },
            { label: "400-500", value: 34 },
            { label: "500-600", value: 28 },
            { label: "600-720", value: 12 },
          ]}
        />

        <div className="grid grid-cols-1 gap-6">
          <Card>
            <CardHeader>
              <CardTitle as="h3" className="text-sm">Top Performers</CardTitle>
            </CardHeader>
            <ul className="space-y-2">
              {TOP_PERFORMERS.map((p, i) => (
                <li key={p.name} className="flex items-center justify-between text-sm">
                  <span className="text-ink-60">#{i + 1} {p.name}</span>
                  <span className="font-mono text-helix font-semibold">{p.score}</span>
                </li>
              ))}
            </ul>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle as="h3" className="text-sm">Bottom Performers</CardTitle>
            </CardHeader>
            <ul className="space-y-2">
              {BOTTOM_PERFORMERS.map((p) => (
                <li key={p.name} className="flex items-center justify-between text-sm">
                  <span className="text-ink-60">{p.name}</span>
                  <span className="font-mono text-signal font-semibold">{p.score}</span>
                </li>
              ))}
            </ul>
          </Card>
        </div>
      </div>

      <Card className="mt-6">
        <CardHeader>
          <CardTitle as="h3" className="text-base">Per-Question Accuracy</CardTitle>
        </CardHeader>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-ink-60/15 text-ink-60 font-mono text-xs">
                <th className="py-2 font-normal">Question</th>
                <th className="py-2 font-normal">Subject</th>
                <th className="py-2 font-normal">Difficulty</th>
                <th className="py-2 font-normal">Accuracy</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-ink-60/10">
              {QUESTION_ACCURACY.map((q) => (
                <tr key={q.id}>
                  <td className="py-3 font-mono text-ink">{q.id}</td>
                  <td className="py-3 text-ink-60">{q.subject}</td>
                  <td className="py-3">
                    <Badge tone={DIFFICULTY_TONE[q.difficulty as keyof typeof DIFFICULTY_TONE]} size="xs">
                      {q.difficulty.toUpperCase()}
                    </Badge>
                  </td>
                  <td className="py-3 font-mono text-ink">{q.accuracy}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </main>
  );
}
