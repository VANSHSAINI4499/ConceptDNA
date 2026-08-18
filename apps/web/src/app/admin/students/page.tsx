"use client";

import { useState } from "react";
import Link from "next/link";
import { Card } from "@/components/Card";
import Badge from "@/components/Badge";
import { FilterChips } from "@/components/forms/FormControls";

interface StudentRow {
  id: string;
  code: string;
  name: string;
  course: string;
  accuracy: number;
  predictedScore: number;
  status: "active" | "at_risk" | "inactive";
}

const MOCK_STUDENTS: StudentRow[] = [
  { id: "1", code: "NEET-0412", name: "Ananya R.", course: "NEET-UG 2026", accuracy: 78, predictedScore: 612, status: "active" },
  { id: "2", code: "NEET-0413", name: "Rohan K.", course: "NEET-UG 2026", accuracy: 54, predictedScore: 441, status: "at_risk" },
  { id: "3", code: "NEET-0414", name: "Priya S.", course: "NEET-UG 2026", accuracy: 88, predictedScore: 655, status: "active" },
  { id: "4", code: "NEET-0415", name: "Vikram T.", course: "NEET-UG 2026", accuracy: 39, predictedScore: 310, status: "at_risk" },
  { id: "5", code: "NEET-0416", name: "Meera N.", course: "NEET-UG 2026", accuracy: 71, predictedScore: 588, status: "active" },
  { id: "6", code: "NEET-0417", name: "Arjun D.", course: "NEET-UG 2026", accuracy: 0, predictedScore: 0, status: "inactive" },
];

const STATUS_TONE = { active: "helix", at_risk: "signal", inactive: "neutral" } as const;
const STATUS_LABEL = { active: "Active", at_risk: "At Risk", inactive: "Inactive" };

export default function AdminStudentsPage() {
  const [filter, setFilter] = useState("all");

  const filtered = filter === "all" ? MOCK_STUDENTS : MOCK_STUDENTS.filter((s) => s.status === filter);

  return (
    <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-12">
      <div className="flex items-center justify-between mb-2">
        <div>
          <h1 className="font-serif text-xl text-ink">Students</h1>
          <p className="mt-1 text-sm text-ink-60">Directory of enrolled students. Data shown is illustrative preview data.</p>
        </div>
      </div>

      <div className="mt-6 mb-4">
        <FilterChips
          selected={filter}
          onChange={setFilter}
          options={[
            { label: "All", value: "all" },
            { label: "Active", value: "active" },
            { label: "At Risk", value: "at_risk" },
            { label: "Inactive", value: "inactive" },
          ]}
        />
      </div>

      <Card padding="none" className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-ink-60/15 bg-paper-muted/50 text-ink-60 font-mono text-xs">
                <th className="py-3 px-5 font-normal">Code</th>
                <th className="py-3 px-4 font-normal">Name</th>
                <th className="py-3 px-4 font-normal">Course</th>
                <th className="py-3 px-4 font-normal">Accuracy</th>
                <th className="py-3 px-4 font-normal">Predicted Score</th>
                <th className="py-3 px-4 font-normal">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-ink-60/10">
              {filtered.map((s) => (
                <tr key={s.id} className="hover:bg-ink-60/5 transition-colors">
                  <td className="py-3.5 px-5 font-mono text-xs text-ink-60">{s.code}</td>
                  <td className="py-3.5 px-4 font-medium text-ink">
                    <Link href={`/admin/students/${s.id}`} className="hover:text-helix transition-colors">
                      {s.name}
                    </Link>
                  </td>
                  <td className="py-3.5 px-4 text-ink-60">{s.course}</td>
                  <td className="py-3.5 px-4 font-mono text-ink">{s.accuracy}%</td>
                  <td className="py-3.5 px-4 font-mono text-ink">{s.predictedScore || "—"}</td>
                  <td className="py-3.5 px-4">
                    <Badge tone={STATUS_TONE[s.status]} size="xs">{STATUS_LABEL[s.status]}</Badge>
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
