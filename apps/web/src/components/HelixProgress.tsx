import React from "react";

export interface HelixProgressProps {
  label: string;
  accuracy: number | null; // 0 - 100
  speedSeconds?: number | null;
  count?: number;
  className?: string;
}

export const HelixProgress: React.FC<HelixProgressProps> = ({
  label,
  accuracy,
  speedSeconds,
  count,
  className = "",
}) => {
  const safeAccuracy = accuracy ?? 0;
  // Calculate strand amplitude and opacity from accuracy & speed
  const normalizedAccuracy = Math.min(100, Math.max(0, safeAccuracy));

  return (
    <div className={`space-y-2 ${className}`}>
      <div className="flex items-center justify-between text-xs">
        <span className="font-serif font-semibold text-ink">{label}</span>
        <div className="flex items-center gap-3 font-mono text-ink-60 text-[11px]">
          {count !== undefined && <span>{count} Qs</span>}
          {speedSeconds !== undefined && speedSeconds !== null && (
            <span>⏱ {speedSeconds}s/Q</span>
          )}
          <span className="font-bold text-helix">
            {accuracy !== null ? `${accuracy}%` : "—%"}
          </span>
        </div>
      </div>

      {/* SVG Braid Helix Container */}
      <div className="relative h-6 w-full rounded-lg bg-paper-muted border border-ink-60/15 overflow-hidden flex items-center px-2">
        <svg className="w-full h-full" preserveAspectRatio="none" viewBox="0 0 200 24">
          <defs>
            <linearGradient id="helixTealGrad" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="#3b82f6" stopOpacity="0.8" />
              <stop offset="100%" stopColor="#3b82f6" stopOpacity="1" />
            </linearGradient>
            <linearGradient id="helixSignalGrad" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="#f59e0b" stopOpacity="0.4" />
              <stop offset="100%" stopColor="#f59e0b" stopOpacity="0.9" />
            </linearGradient>
          </defs>

          {/* Background Track */}
          <rect x="0" y="0" width="200" height="24" fill="transparent" />

          {/* Strand 1 (Accuracy Wave) */}
          <path
            d={`M 0 12 Q 25 ${12 - (normalizedAccuracy / 100) * 8}, 50 12 T 100 12 T 150 12 T 200 12`}
            fill="none"
            stroke="url(#helixTealGrad)"
            strokeWidth="3"
            strokeLinecap="round"
          />

          {/* Strand 2 (Speed/Applied Master Braid Wave) */}
          <path
            d={`M 0 12 Q 25 ${12 + (normalizedAccuracy / 100) * 8}, 50 12 T 100 12 T 150 12 T 200 12`}
            fill="none"
            stroke="url(#helixSignalGrad)"
            strokeWidth="2.5"
            strokeDasharray="4 2"
            strokeLinecap="round"
          />

          {/* Active Fill Bar Overlay */}
          <rect
            x="0"
            y="21"
            width={(normalizedAccuracy / 100) * 200}
            height="3"
            fill="#3b82f6"
            rx="1.5"
          />
        </svg>
      </div>
    </div>
  );
};

export default HelixProgress;
