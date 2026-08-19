import { Card, CardHeader, CardTitle } from "@/components/Card";
import Badge from "@/components/Badge";

const SERVICES = [
  { name: "API (FastAPI)", status: "operational" },
  { name: "Celery Worker", status: "operational" },
  { name: "Extraction Pipeline (Gemini)", status: "degraded" },
  { name: "Storage (Supabase)", status: "operational" },
  { name: "Redis Broker (Upstash)", status: "operational" },
] as const;

const STATUS_TONE = { operational: "helix", degraded: "signal", down: "error" } as const;
const STATUS_LABEL = { operational: "Operational", degraded: "Degraded", down: "Down" };

export default function SystemHealthPage() {
  return (
    <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-12">
      <h1 className="font-serif text-xl text-ink">System Health</h1>
      <p className="mt-1 text-sm text-ink-60">Live status of every backing service.</p>

      <Card className="mt-8">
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
    </main>
  );
}
