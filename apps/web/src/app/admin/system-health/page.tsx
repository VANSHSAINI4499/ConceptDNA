"use client";

import { useState } from "react";
import { Card, CardHeader, CardTitle, CardDescription } from "@/components/Card";
import Badge from "@/components/Badge";
import Button from "@/components/Button";
import { Textarea } from "@/components/forms/FormControls";

const SERVICES = [
  { name: "API (FastAPI)", status: "operational" },
  { name: "Celery Worker", status: "operational" },
  { name: "Extraction Pipeline (Gemini)", status: "degraded" },
  { name: "Storage (Supabase)", status: "operational" },
  { name: "Redis Broker (Upstash)", status: "operational" },
] as const;

const STATUS_TONE = { operational: "helix", degraded: "signal", down: "error" } as const;
const STATUS_LABEL = { operational: "Operational", degraded: "Degraded", down: "Down" };

const AUDIT_LOG = [
  { actor: "admin.test@conceptdna.internal", action: "Approved question Q51", time: "2 min ago" },
  { actor: "admin.test@conceptdna.internal", action: "Ran classification job on upload e790b4be…", time: "1 hr ago" },
  { actor: "system", action: "Extraction job 51666f87… completed — 18/18 pages", time: "3 hrs ago" },
  { actor: "admin.test@conceptdna.internal", action: "Rejected question Q112 (duplicate)", time: "5 hrs ago" },
];

export default function SystemHealthPage() {
  const [message, setMessage] = useState("");

  return (
    <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-12">
      <h1 className="font-serif text-xl text-ink">System Health &amp; Notifications</h1>
      <p className="mt-1 text-sm text-ink-60">Service status, recent admin actions, and targeted notices.</p>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mt-8">
        <Card>
          <CardHeader>
            <CardTitle as="h3" className="text-base">Service Status</CardTitle>
          </CardHeader>
          <ul className="space-y-3">
            {SERVICES.map((s) => (
              <li key={s.name} className="flex items-center justify-between text-sm">
                <span className="text-ink">{s.name}</span>
                <Badge tone={STATUS_TONE[s.status]} size="xs" dot>{STATUS_LABEL[s.status]}</Badge>
              </li>
            ))}
          </ul>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle as="h3" className="text-base">Audit Log</CardTitle>
          </CardHeader>
          <ul className="space-y-3">
            {AUDIT_LOG.map((entry, i) => (
              <li key={i} className="text-sm border-b border-ink-60/10 last:border-0 pb-3 last:pb-0">
                <p className="text-ink">{entry.action}</p>
                <p className="text-xs text-ink-60 mt-0.5 font-mono">{entry.actor} · {entry.time}</p>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <Card className="mt-6">
        <CardHeader>
          <CardTitle as="h3" className="text-base">Targeted Notification</CardTitle>
          <CardDescription>Send a notice to a student segment (e.g. students with a pending consent gate).</CardDescription>
        </CardHeader>
        <div className="space-y-4">
          <label className="block">
            <span className="text-sm text-ink-60">Audience</span>
            <select className="mt-1 w-full rounded-md border border-ink-60/20 bg-paper px-3 py-2.5 text-sm text-ink outline-none focus:border-helix">
              <option>All Students</option>
              <option>Consent Pending</option>
              <option>Inactive 7+ Days</option>
              <option>At-Risk (Accuracy &lt; 50%)</option>
            </select>
          </label>
          <Textarea
            label="Message"
            placeholder="e.g. Your Diagnostic Test results are ready to review."
            value={message}
            onChange={(e) => setMessage(e.target.value)}
          />
          <div className="flex justify-end">
            <Button disabled={!message.trim()}>Send Notification</Button>
          </div>
        </div>
      </Card>
    </main>
  );
}
