import { Card } from "@/components/Card";
import { SparklesIcon } from "@/components/Icons";

interface InsightCardProps {
  insights: string[];
}

export default function InsightCard({ insights }: InsightCardProps) {
  return (
    <Card className="p-5 border-rank/25 bg-rank/5">
      <div className="flex items-center gap-2 mb-3">
        <SparklesIcon size={16} className="text-rank" />
        <h4 className="font-serif text-sm font-semibold text-ink">Performance Insight</h4>
      </div>
      {insights.length === 0 ? (
        <p className="text-xs text-ink-60">
          Complete a few more tests to unlock insights comparing your practice and mock performance.
        </p>
      ) : (
        <ul className="space-y-2">
          {insights.map((insight) => (
            <li key={insight} className="text-xs text-ink leading-relaxed flex gap-2">
              <span className="text-rank">•</span>
              <span>{insight}</span>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
