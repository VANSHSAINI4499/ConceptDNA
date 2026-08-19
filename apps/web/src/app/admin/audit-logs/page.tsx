import { Card, CardHeader, CardTitle } from "@/components/Card";

const AUDIT_LOG = [
  { actor: "admin.test@conceptdna.internal", action: "Approved question Q51", time: "2 min ago" },
  { actor: "admin.test@conceptdna.internal", action: "Ran classification job on upload e790b4be…", time: "1 hr ago" },
  { actor: "system", action: "Extraction job 51666f87… completed — 18/18 pages", time: "3 hrs ago" },
  { actor: "admin.test@conceptdna.internal", action: "Rejected question Q112 (duplicate)", time: "5 hrs ago" },
];

export default function AuditLogsPage() {
  return (
    <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-12">
      <h1 className="font-serif text-xl text-ink">Audit Logs</h1>
      <p className="mt-1 text-sm text-ink-60">Every admin action, most recent first. Preview data.</p>

      <Card className="mt-8">
        <CardHeader>
          <CardTitle as="h3" className="text-base">Recent Actions</CardTitle>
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
    </main>
  );
}
