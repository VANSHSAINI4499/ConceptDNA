import { Card, CardHeader, CardTitle, CardDescription } from "@/components/Card";
import Badge from "@/components/Badge";
import Button from "@/components/Button";
import type { ProgressData } from "./types";
import { byChronological, computeInsights, computeMockStats, computePracticeStats } from "./progress-utils";
import InsightCard from "./insight-card";

interface OverviewViewProps {
  data: ProgressData;
  onSelectTab: (tab: "practice" | "mock" | "diagnostic") => void;
}

export default function OverviewView({ data, onSelectTab }: OverviewViewProps) {
  const practice = computePracticeStats(byChronological(data.practice));
  const mock = computeMockStats(byChronological(data.mock));
  const diagnostic = byChronological(data.diagnostic);
  const latestDiagnostic = diagnostic[diagnostic.length - 1] ?? null;
  const insights = computeInsights(data);

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        <SummaryCard
          title="Practice"
          tone="neutral"
          metricLabel="Current Accuracy"
          metricValue={practice.current !== null ? `${practice.current}%` : "—"}
          delta={practice.changeVsPrevious}
          attemptCount={practice.attemptCount}
          onView={() => onSelectTab("practice")}
        />
        <SummaryCard
          title="Mock"
          tone="rank"
          metricLabel="Current Accuracy"
          metricValue={mock.currentAccuracy !== null ? `${mock.currentAccuracy}%` : "—"}
          secondaryValue={mock.currentScore !== null ? `Score: ${mock.currentScore}` : undefined}
          delta={mock.changeVsPrevious}
          attemptCount={mock.attemptCount}
          onView={() => onSelectTab("mock")}
        />
        <SummaryCard
          title="Diagnostic"
          tone="helix"
          metricLabel="Baseline Accuracy"
          metricValue={latestDiagnostic?.accuracy_percentage !== null && latestDiagnostic ? `${latestDiagnostic.accuracy_percentage}%` : "—"}
          attemptCount={diagnostic.length}
          onView={() => onSelectTab("diagnostic")}
        />
      </div>

      <InsightCard insights={insights} />
    </div>
  );
}

function SummaryCard({
  title,
  tone,
  metricLabel,
  metricValue,
  secondaryValue,
  delta,
  attemptCount,
  onView,
}: {
  title: string;
  tone: "helix" | "rank" | "neutral";
  metricLabel: string;
  metricValue: string;
  secondaryValue?: string;
  delta?: number | null;
  attemptCount: number;
  onView: () => void;
}) {
  return (
    <Card className="p-5 flex flex-col justify-between">
      <div>
        <CardHeader className="mb-3">
          <div className="flex items-center justify-between">
            <CardTitle className="text-sm">{title}</CardTitle>
            <Badge tone={tone}>{attemptCount} {attemptCount === 1 ? "Attempt" : "Attempts"}</Badge>
          </div>
          <CardDescription className="text-[11px]">{metricLabel}</CardDescription>
        </CardHeader>
        <div className="flex items-baseline gap-2 flex-wrap">
          <span className="font-mono text-3xl font-bold tabular-nums text-ink">{metricValue}</span>
          {delta != null && delta !== 0 && (
            <span className={`text-xs font-mono font-semibold ${delta > 0 ? "text-helix" : "text-signal"}`}>
              {delta > 0 ? "+" : ""}
              {delta}% vs previous
            </span>
          )}
        </div>
        {secondaryValue && <p className="text-xs text-ink-60 mt-1 font-mono">{secondaryValue}</p>}
      </div>
      <div className="mt-4 pt-3 border-t border-ink-60/10">
        <Button variant="secondary" size="sm" onClick={onView} className="w-full">
          View {title} Details →
        </Button>
      </div>
    </Card>
  );
}
