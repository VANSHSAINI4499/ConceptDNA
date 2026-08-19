import React from "react";

export interface HelixProgressProps {
  label: string;
  /** 0-100, Bayesian-shrunk accuracy — see app/analytics/mastery.py */
  accuracyMastery: number;
  /** 0-100, speed relative to the student's own overall average */
  speedMastery: number;
  /** 0-1, how much data backs this — controls strand width/opacity per Design.md */
  confidence: number;
  questionsAttempted?: number;
  className?: string;
}

const VIEW_WIDTH = 240;
const VIEW_HEIGHT = 40;
const MIDLINE = VIEW_HEIGHT / 2;
const OFFSET_RANGE = 10; // how far a strand's own mastery shifts its baseline
const AMPLITUDE = 6; // the braid's crossing wave

function strandPath(baselineY: number, phase: number): string {
  // Four half-cycles across the width, phase-shifted per strand so the
  // two strands actually cross (the "braid") rather than running parallel.
  const points: string[] = [];
  const steps = 24;
  for (let i = 0; i <= steps; i++) {
    const x = (VIEW_WIDTH / steps) * i;
    const angle = (i / steps) * Math.PI * 4 + phase;
    const y = baselineY + Math.sin(angle) * AMPLITUDE;
    points.push(`${i === 0 ? "M" : "L"} ${x.toFixed(1)} ${y.toFixed(1)}`);
  }
  return points.join(" ");
}

export const HelixProgress: React.FC<HelixProgressProps> = ({
  label,
  accuracyMastery,
  speedMastery,
  confidence,
  questionsAttempted,
  className = "",
}) => {
  const clampedConfidence = Math.max(0, Math.min(1, confidence));
  const strokeWidth = 1.5 + clampedConfidence * 2.5; // 1.5 (barely-there) to 4 (confident)
  const opacity = 0.35 + clampedConfidence * 0.65; // 0.35 to 1

  const accuracyBaseline = MIDLINE - ((accuracyMastery - 50) / 50) * OFFSET_RANGE;
  const speedBaseline = MIDLINE - ((speedMastery - 50) / 50) * OFFSET_RANGE;

  return (
    <div className={`space-y-1.5 ${className}`}>
      <div className="flex items-center justify-between text-xs">
        <span className="font-serif font-medium text-ink truncate">{label}</span>
        <div className="flex items-center gap-2.5 font-mono text-[10px] text-ink-60 shrink-0">
          {questionsAttempted !== undefined && <span>{questionsAttempted}q</span>}
          <span className="text-[#3b82f6] font-semibold">{Math.round(accuracyMastery)}%</span>
          <span className="text-[#8b5cf6] font-semibold">{Math.round(speedMastery)}%</span>
        </div>
      </div>

      <svg
        className="w-full"
        height={VIEW_HEIGHT}
        viewBox={`0 0 ${VIEW_WIDTH} ${VIEW_HEIGHT}`}
        preserveAspectRatio="none"
      >
        <path
          d={strandPath(accuracyBaseline, 0)}
          fill="none"
          stroke="#3b82f6"
          strokeWidth={strokeWidth}
          strokeOpacity={opacity}
          strokeLinecap="round"
        />
        <path
          d={strandPath(speedBaseline, Math.PI)}
          fill="none"
          stroke="#8b5cf6"
          strokeWidth={strokeWidth}
          strokeOpacity={opacity}
          strokeLinecap="round"
        />
      </svg>
    </div>
  );
};

export default HelixProgress;
