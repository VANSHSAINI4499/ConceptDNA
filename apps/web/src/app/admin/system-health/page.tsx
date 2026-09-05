import { requireAdmin } from "@/lib/require-admin";
import { getSystemHealth } from "@/lib/api";
import PageHeader from "@/components/admin/PageHeader";
import Badge from "@/components/Badge";
import { Card, CardHeader, CardTitle } from "@/components/Card";

const STATUS_TONE = { operational: "helix", degraded: "signal", down: "error", not_configured: "neutral" } as const;
const STATUS_LABEL = { operational: "Operational", degraded: "Degraded", down: "Down", not_configured: "Not configured" };

export default async function SystemHealthPage() {
  const { accessToken } = await requireAdmin();
  const health = await getSystemHealth(accessToken);

  return (
    <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-12">
      <PageHeader title="System Health" subtitle="Every check below is real — no fake status ticks." />
      <Card className="mt-8">
        <CardHeader>
          <CardTitle as="h3" className="text-base">Live checks</CardTitle>
        </CardHeader>
        <ul className="space-y-4">
          {health.checks.map((c) => (
            <li key={c.name} className="border-b border-ink-60/10 pb-3 text-sm last:border-0 last:pb-0">
              <div className="flex items-center justify-between">
                <span className="text-ink">{c.name}</span>
                <Badge tone={STATUS_TONE[c.status]} size="xs" dot>
                  {STATUS_LABEL[c.status]}
                </Badge>
              </div>
              <p className="mt-1 text-xs text-ink-60">{c.detail}</p>
            </li>
          ))}
        </ul>
      </Card>
    </main>
  );
}
