import React from "react";
import { Card } from "./Card";
import Badge from "./Badge";

export interface StatCardProps {
  label: string;
  value: string | number;
  unit?: string;
  delta?: { value: string; positive?: boolean };
  tone?: "helix" | "signal" | "rank" | "neutral";
  icon?: React.ReactNode;
  preview?: boolean;
  className?: string;
}

export const StatCard: React.FC<StatCardProps> = ({
  label,
  value,
  unit,
  delta,
  tone = "neutral",
  icon,
  preview = false,
  className = "",
}) => {
  const valueToneClass =
    tone === "helix" ? "text-helix" : tone === "signal" ? "text-signal" : tone === "rank" ? "text-rank" : "text-ink";

  return (
    <Card className={`relative ${className}`}>
      <div className="flex items-start justify-between mb-2">
        <span className="text-xs font-medium text-ink-60">{label}</span>
        {icon && <span className="text-ink-60/70">{icon}</span>}
      </div>
      <div className="flex items-baseline gap-1.5">
        <span className={`font-mono text-2xl font-bold tabular-nums ${valueToneClass}`}>{value}</span>
        {unit && <span className="text-xs text-ink-60">{unit}</span>}
      </div>
      {delta && (
        <div className={`mt-1.5 text-[11px] font-mono ${delta.positive ? "text-green-400" : "text-red-400"}`}>
          {delta.positive ? "▲" : "▼"} {delta.value}
        </div>
      )}
      {preview && (
        <Badge tone="neutral" size="xs" className="absolute top-3 right-3">
          Preview
        </Badge>
      )}
    </Card>
  );
};

export default StatCard;
