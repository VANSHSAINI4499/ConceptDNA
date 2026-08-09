import * as React from "react";

interface ProgressProps {
  value: number; // 0 to 100 or current
  max?: number; // defaults to 100
  label?: string;
  showValue?: boolean;
  className?: string;
  tone?: "helix" | "signal" | "rank";
}

const BAR_TONES = {
  helix: "bg-helix",
  signal: "bg-signal",
  rank: "bg-rank",
};

export default function Progress({
  value,
  max = 100,
  label,
  showValue = false,
  className = "",
  tone = "helix",
}: ProgressProps) {
  const percentage = Math.min(100, Math.max(0, (value / max) * 100));

  return (
    <div className={`w-full ${className}`}>
      {(label || showValue) && (
        <div className="mb-1.5 flex items-center justify-between text-xs text-ink-60">
          {label && <span>{label}</span>}
          {showValue && (
            <span className="font-mono tabular-nums">
              {Math.round(percentage)}%
            </span>
          )}
        </div>
      )}
      <div className="h-2 w-full overflow-hidden rounded-full bg-ink-60/15">
        <div
          className={`h-full transition-all duration-300 ${BAR_TONES[tone]}`}
          style={{ width: `${percentage}%` }}
        />
      </div>
    </div>
  );
}
