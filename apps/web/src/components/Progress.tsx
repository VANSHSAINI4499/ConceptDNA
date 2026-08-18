import React from "react";

export interface ProgressProps extends React.HTMLAttributes<HTMLDivElement> {
  value: number; // 0 - 100
  max?: number;
  tone?: "helix" | "signal" | "rank" | "gradient";
  size?: "sm" | "md" | "lg";
  label?: string;
  showValue?: boolean;
}

export const Progress: React.FC<ProgressProps> = ({
  value,
  max = 100,
  tone = "helix",
  size = "md",
  label,
  showValue = true,
  className = "",
  ...props
}) => {
  const percentage = Math.min(100, Math.max(0, (value / max) * 100));

  const toneClasses = {
    helix: "bg-helix shadow-[0_0_8px_rgba(23,163,152,0.4)]",
    signal: "bg-signal shadow-[0_0_8px_rgba(224,142,69,0.4)]",
    rank: "bg-rank shadow-[0_0_8px_rgba(107,92,165,0.4)]",
    gradient: "bg-gradient-to-r from-helix via-signal to-rank",
  };

  const heightClasses = {
    sm: "h-1.5",
    md: "h-2.5",
    lg: "h-4",
  };

  return (
    <div className={`w-full space-y-1.5 ${className}`} {...props}>
      {(label || showValue) && (
        <div className="flex items-center justify-between text-xs text-ink-60">
          {label && <span>{label}</span>}
          {showValue && (
            <span className="font-mono tabular-nums font-semibold text-ink">
              {Math.round(percentage)}%
            </span>
          )}
        </div>
      )}

      <div className={`w-full bg-ink-60/15 rounded-full overflow-hidden ${heightClasses[size]}`}>
        <div
          className={`h-full rounded-full transition-all duration-500 ease-out ${toneClasses[tone]}`}
          style={{ width: `${percentage}%` }}
        />
      </div>
    </div>
  );
};

export default Progress;
