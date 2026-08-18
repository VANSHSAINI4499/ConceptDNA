import React from "react";

export interface ProgressRingProps {
  value: number; // 0 - 100
  size?: number;
  strokeWidth?: number;
  tone?: "helix" | "signal" | "rank";
  label?: string;
  sublabel?: string;
}

export const ProgressRing: React.FC<ProgressRingProps> = ({
  value,
  size = 120,
  strokeWidth = 10,
  tone = "helix",
  label,
  sublabel,
}) => {
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const progress = Math.min(100, Math.max(0, value));
  const strokeDashoffset = circumference - (progress / 100) * circumference;

  const toneColors = {
    helix: "#3b82f6",
    signal: "#f59e0b",
    rank: "#8b5cf6",
  };

  return (
    <div className="relative inline-flex items-center justify-center">
      <svg width={size} height={size} className="transform -rotate-90">
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          stroke="rgba(107, 111, 128, 0.15)"
          strokeWidth={strokeWidth}
          fill="transparent"
        />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          stroke={toneColors[tone]}
          strokeWidth={strokeWidth}
          strokeDasharray={circumference}
          strokeDashoffset={strokeDashoffset}
          strokeLinecap="round"
          fill="transparent"
          className="transition-all duration-700 ease-out"
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
        <span className="font-mono text-xl font-bold tabular-nums text-ink">{Math.round(value)}%</span>
        {label && <span className="text-[10px] text-ink-60 font-medium">{label}</span>}
        {sublabel && <span className="text-[9px] text-ink-60/70">{sublabel}</span>}
      </div>
    </div>
  );
};

export interface DonutSegment {
  label: string;
  value: number;
  color: string;
}

export const DonutChart: React.FC<{ data: DonutSegment[]; size?: number }> = ({ data, size = 160 }) => {
  const total = data.reduce((acc, d) => acc + d.value, 0) || 1;

  const segmentsWithOffset = data.reduce<Array<DonutSegment & { percentage: number; offset: number }>>(
    (acc, d) => {
      const percentage = (d.value / total) * 100;
      const currentAngleSum = acc.reduce((sum, item) => sum + item.percentage, 0);
      acc.push({ ...d, percentage, offset: -currentAngleSum });
      return acc;
    },
    []
  );

  return (
    <div className="flex items-center gap-6">
      <div className="relative" style={{ width: size, height: size }}>
        <svg width={size} height={size} viewBox="0 0 100 100" className="transform -rotate-90">
          {segmentsWithOffset.map((d, i) => {
            const strokeDasharray = `${d.percentage} ${100 - d.percentage}`;

            return (
              <circle
                key={i}
                cx="50"
                cy="50"
                r="40"
                fill="transparent"
                stroke={d.color}
                strokeWidth="16"
                strokeDasharray={strokeDasharray}
                strokeDashoffset={d.offset}
                className="transition-all duration-500"
              />
            );
          })}
        </svg>
      </div>

      <div className="space-y-2">
        {data.map((d, i) => (
          <div key={i} className="flex items-center gap-2 text-xs">
            <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: d.color }} />
            <span className="text-ink-60">{d.label}:</span>
            <span className="font-mono font-semibold text-ink">{d.value}</span>
          </div>
        ))}
      </div>
    </div>
  );
};

export interface RadarAxis {
  label: string;
  value: number; // 0 - 100
}

export const RadarChart: React.FC<{ data: RadarAxis[]; size?: number; tone?: "helix" | "rank" }> = ({
  data,
  size = 220,
  tone = "helix",
}) => {
  const toneColor = tone === "helix" ? "#3b82f6" : "#8b5cf6";
  const center = size / 2;
  const radius = center - 28;
  const rings = [0.25, 0.5, 0.75, 1];
  const angleFor = (i: number) => (Math.PI * 2 * i) / data.length - Math.PI / 2;

  const pointFor = (i: number, scale: number) => {
    const angle = angleFor(i);
    return [center + Math.cos(angle) * radius * scale, center + Math.sin(angle) * radius * scale];
  };

  const polygonPoints = data
    .map((d, i) => pointFor(i, Math.min(100, Math.max(0, d.value)) / 100).join(","))
    .join(" ");

  return (
    <div className="flex items-center justify-center">
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
        {rings.map((r) => (
          <polygon
            key={r}
            points={data.map((_, i) => pointFor(i, r).join(",")).join(" ")}
            fill="none"
            stroke="rgba(255,255,255,0.08)"
            strokeWidth="1"
          />
        ))}
        {data.map((_, i) => {
          const [x, y] = pointFor(i, 1);
          return (
            <line key={i} x1={center} y1={center} x2={x} y2={y} stroke="rgba(255,255,255,0.08)" strokeWidth="1" />
          );
        })}
        <polygon points={polygonPoints} fill={toneColor} fillOpacity="0.18" stroke={toneColor} strokeWidth="2" />
        {data.map((d, i) => {
          const [x, y] = pointFor(i, 1);
          return <circle key={i} cx={x} cy={y} r="3" fill={toneColor} />;
        })}
        {data.map((d, i) => {
          const [lx, ly] = pointFor(i, 1.18);
          return (
            <text
              key={i}
              x={lx}
              y={ly}
              textAnchor="middle"
              dominantBaseline="middle"
              className="fill-ink-60"
              fontSize="10"
              fontFamily="var(--font-sans)"
            >
              {d.label}
            </text>
          );
        })}
      </svg>
    </div>
  );
};

export const ActivityHeatmap: React.FC<{ weeks?: number }> = ({ weeks = 12 }) => {
  const days = Array.from({ length: weeks * 7 });

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between text-xs text-ink-60">
        <span>Study Activity Heatmap</span>
        <span className="font-mono text-[10px]">Past {weeks} Weeks</span>
      </div>
      <div className="grid grid-rows-7 grid-flow-col gap-1.5 p-3 rounded-xl bg-paper-card border border-ink-60/15 overflow-x-auto">
        {days.map((_, i) => {
          const intensity = (i % 5);
          const bgColors = [
            "bg-ink-60/10",
            "bg-helix/20",
            "bg-helix/40",
            "bg-helix/70",
            "bg-helix",
          ];
          return (
            <div
              key={i}
              className={`h-3.5 w-3.5 rounded-xs transition-colors hover:scale-110 ${bgColors[intensity]}`}
              title={`Day ${i + 1}: ${intensity * 15} Qs`}
            />
          );
        })}
      </div>
    </div>
  );
};
