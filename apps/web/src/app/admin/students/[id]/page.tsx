import Link from "next/link";
import { Card, CardHeader, CardTitle } from "@/components/Card";
import Badge from "@/components/Badge";
import StatCard from "@/components/StatCard";
import MetricChart from "@/components/MetricChart";
import { RadarChart, DonutChart } from "@/components/dataviz/DataVizCharts";
import { ArrowLeftIcon } from "@/components/Icons";

export default async function Student360Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;

  return (
    <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-12">
      <Link href="/admin/students" className="inline-flex items-center gap-1.5 text-xs text-ink-60 hover:text-ink mb-4">
        <ArrowLeftIcon size={12} /> Back to Students
      </Link>

      <div className="flex items-center justify-between mb-8">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="font-serif text-xl text-ink">Student 360° — Ananya R.</h1>
            <Badge tone="helix" size="xs">Active</Badge>
          </div>
          <p className="mt-1 text-sm text-ink-60 font-mono">Code: NEET-0412 · Record #{id}</p>
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-5 mb-8">
        <StatCard label="Predicted Score" value={612} unit="/ 720" tone="rank" />
        <StatCard label="Predicted Rank" value="4,821" tone="rank" />
        <StatCard label="Overall Accuracy" value="78%" tone="helix" />
        <StatCard label="Tests Completed" value={14} tone="helix" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-8">
        <MetricChart
          title="Preparation Trend"
          type="sparkline"
          data={[
            { label: "T1", value: 540 },
            { label: "T2", value: 561 },
            { label: "T3", value: 578 },
            { label: "T4", value: 590 },
            { label: "T5", value: 598 },
            { label: "T6", value: 612 },
          ]}
        />
        <Card className="flex flex-col items-center">
          <h4 className="font-serif text-sm font-semibold text-ink mb-4 self-start">Subject Performance</h4>
          <DonutChart
            size={150}
            data={[
              { label: "Physics", value: 68, color: "#3b82f6" },
              { label: "Chemistry", value: 74, color: "#ef4444" },
              { label: "Botany", value: 82, color: "#22c55e" },
              { label: "Zoology", value: 71, color: "#8b5cf6" },
            ]}
          />
        </Card>
        <Card className="flex flex-col items-center">
          <h4 className="font-serif text-sm font-semibold text-ink mb-2 self-start">Learning DNA</h4>
          <RadarChart
            tone="rank"
            data={[
              { label: "Accuracy", value: 78 },
              { label: "Time Mgmt", value: 55 },
              { label: "Concept Strength", value: 72 },
              { label: "Consistency", value: 66 },
              { label: "Question Selection", value: 60 },
              { label: "Mistake Pattern", value: 48 },
            ]}
          />
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle as="h3" className="text-base">Recent Tests</CardTitle>
        </CardHeader>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-ink-60/15 text-ink-60 font-mono text-xs">
                <th className="py-2 font-normal">Test</th>
                <th className="py-2 font-normal">Score</th>
                <th className="py-2 font-normal">Accuracy</th>
                <th className="py-2 font-normal">Date</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-ink-60/10">
              {[
                { name: "NEET Full Test #04", score: 612, accuracy: 78, date: "Aug 12, 2026" },
                { name: "Chapter Test — Thermodynamics", score: 34, accuracy: 85, date: "Aug 8, 2026" },
                { name: "NEET Full Test #03", score: 598, accuracy: 74, date: "Jul 29, 2026" },
              ].map((t) => (
                <tr key={t.name}>
                  <td className="py-3 text-ink font-medium">{t.name}</td>
                  <td className="py-3 font-mono text-ink">{t.score}</td>
                  <td className="py-3 font-mono text-ink-60">{t.accuracy}%</td>
                  <td className="py-3 text-ink-60">{t.date}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </main>
  );
}
