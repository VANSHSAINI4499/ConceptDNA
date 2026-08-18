import React from "react";

export interface DataPoint {
  label: string;
  value: number;
  secondaryValue?: number;
}

export interface MetricChartProps {
  title?: string;
  data: DataPoint[];
  type?: "bar" | "sparkline";
  height?: number;
  className?: string;
}

export const MetricChart: React.FC<MetricChartProps> = ({
  title,
  data,
  type = "bar",
  height = 160,
  className = "",
}) => {
  if (!data || data.length === 0) {
    return (
      <div className={`p-6 text-center text-xs text-ink-60 bg-paper-card rounded-xl border border-ink-60/15 ${className}`}>
        No metric data available
      </div>
    );
  }

  const maxValue = Math.max(...data.map((d) => d.value), 100);

  return (
    <div className={`p-5 bg-paper-card rounded-xl border border-ink-60/15 space-y-4 ${className}`}>
      {title && (
        <div className="flex items-center justify-between">
          <h4 className="font-serif text-sm font-semibold text-ink">{title}</h4>
          <span className="text-[10px] font-mono text-ink-60 uppercase tracking-wider">
            {data.length} Data Points
          </span>
        </div>
      )}

      {type === "bar" ? (
        <div className="flex items-end gap-3 w-full" style={{ height: `${height}px` }}>
          {data.map((d, i) => {
            const barHeight = Math.max(8, (d.value / maxValue) * (height - 28));

            return (
              <div key={i} className="flex-1 flex flex-col items-center gap-1.5 h-full justify-end group">
                <div className="text-[10px] font-mono font-semibold text-helix opacity-0 group-hover:opacity-100 transition-opacity">
                  {d.value}%
                </div>
                <div
                  className="w-full bg-helix/80 rounded-t-sm transition-all duration-300 group-hover:bg-helix shadow-xs"
                  style={{ height: `${barHeight}px` }}
                />
                <span className="text-[10px] font-mono text-ink-60 truncate w-full text-center">
                  {d.label}
                </span>
              </div>
            );
          })}
        </div>
      ) : (
        <div className="relative w-full overflow-hidden" style={{ height: `${height}px` }}>
          <svg className="w-full h-full" viewBox={`0 0 ${data.length * 40} ${height}`}>
            <polyline
              fill="none"
              stroke="#3b82f6"
              strokeWidth="2.5"
              strokeLinecap="round"
              strokeLinejoin="round"
              points={data
                .map(
                  (d, i) =>
                    `${i * 40 + 20},${height - 20 - (d.value / maxValue) * (height - 40)}`
                )
                .join(" ")}
            />
            {data.map((d, i) => {
              const cx = i * 40 + 20;
              const cy = height - 20 - (d.value / maxValue) * (height - 40);
              return (
                <circle
                  key={i}
                  cx={cx}
                  cy={cy}
                  r="4"
                  fill="#121a3c"
                  stroke="#3b82f6"
                  strokeWidth="2"
                />
              );
            })}
          </svg>
        </div>
      )}
    </div>
  );
};

export default MetricChart;
