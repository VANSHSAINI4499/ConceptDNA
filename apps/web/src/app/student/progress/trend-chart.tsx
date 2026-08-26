"use client";

import { useState } from "react";

export interface TrendPoint {
  label: string; // x-axis label (short date)
  value: number;
  tooltipTitle: string;
  tooltipLines: { label: string; value: string }[];
}

interface TrendChartProps {
  title: string;
  subtitle?: string;
  points: TrendPoint[];
  yDomain: [number, number];
  yTickFormat: (value: number) => string;
  color: string;
  height?: number;
}

const POINT_SPACING = 72;
const LEFT_AXIS_WIDTH = 44;
const RIGHT_PADDING = 24;
const TOP_PADDING = 20;
const BOTTOM_PADDING = 30;
const TICK_COUNT = 4; // 5 gridlines: min, +25%, +50%, +75%, max

// A single-series trend line — deliberately one series per chart (never an
// overlay of subjects/assessment types) per the "one axis, no spaghetti
// chart" requirement. Raw pixel SVG coordinates (not a percentage
// viewBox) so the hover tooltip can be positioned with the exact same
// math used to place the point, and so many points scroll horizontally at
// a fixed, readable spacing instead of compressing into unreadable mush.
export default function TrendChart({ title, subtitle, points, yDomain, yTickFormat, color, height = 220 }: TrendChartProps) {
  const [hovered, setHovered] = useState<number | null>(null);

  const plotHeight = height - TOP_PADDING - BOTTOM_PADDING;
  const plotWidth = Math.max(points.length - 1, 0) * POINT_SPACING;
  const svgWidth = LEFT_AXIS_WIDTH + plotWidth + RIGHT_PADDING;

  const [yMin, yMax] = yDomain;
  const range = yMax - yMin || 1;

  const xFor = (i: number) => LEFT_AXIS_WIDTH + i * POINT_SPACING;
  const yFor = (value: number) => TOP_PADDING + plotHeight - ((value - yMin) / range) * plotHeight;

  const ticks = Array.from({ length: TICK_COUNT + 1 }, (_, i) => yMin + (range * i) / TICK_COUNT);

  // Avoid crowding the x-axis once there are many attempts — label every
  // point up to 8, then thin out so text never overlaps.
  const labelEvery = points.length <= 8 ? 1 : Math.ceil(points.length / 8);

  const linePath = points.map((p, i) => `${i === 0 ? "M" : "L"} ${xFor(i)} ${yFor(p.value)}`).join(" ");
  const hoveredPoint = hovered !== null ? points[hovered] : null;

  return (
    <div className="p-5 bg-paper-card rounded-xl border border-ink-60/15">
      <div className="flex items-start justify-between mb-4 gap-4">
        <div>
          <h4 className="font-serif text-sm font-semibold text-ink">{title}</h4>
          {subtitle && <p className="text-xs text-ink-60 mt-0.5">{subtitle}</p>}
        </div>
        <span className="text-[10px] font-mono text-ink-60 uppercase tracking-wider shrink-0">
          {points.length} {points.length === 1 ? "Attempt" : "Attempts"}
        </span>
      </div>

      <div className="relative overflow-x-auto">
        <svg width={svgWidth} height={height} role="img" aria-label={title} className="overflow-visible">
          {/* Gridlines + Y-axis labels */}
          {ticks.map((t, i) => {
            const y = yFor(t);
            return (
              <g key={i}>
                <line
                  x1={LEFT_AXIS_WIDTH}
                  y1={y}
                  x2={svgWidth - RIGHT_PADDING}
                  y2={y}
                  stroke="var(--color-ink-60)"
                  strokeOpacity={0.12}
                  strokeWidth={1}
                />
                <text x={LEFT_AXIS_WIDTH - 8} y={y} textAnchor="end" dominantBaseline="middle" fontSize={9} fill="var(--color-ink-60)">
                  {yTickFormat(t)}
                </text>
              </g>
            );
          })}

          {/* X-axis labels */}
          {points.map((p, i) =>
            i % labelEvery === 0 ? (
              <text
                key={i}
                x={xFor(i)}
                y={height - 8}
                textAnchor="middle"
                fontSize={9}
                fill="var(--color-ink-60)"
              >
                {p.label}
              </text>
            ) : null,
          )}

          {points.length > 1 && <path d={linePath} fill="none" stroke={color} strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" />}

          {points.map((p, i) => (
            <g key={i}>
              {/* Larger, invisible hit target — the visible marker stays small. */}
              <circle
                cx={xFor(i)}
                cy={yFor(p.value)}
                r={14}
                fill="transparent"
                tabIndex={0}
                role="button"
                aria-label={`${p.tooltipTitle}: ${yTickFormat(p.value)}`}
                onMouseEnter={() => setHovered(i)}
                onMouseLeave={() => setHovered(null)}
                onFocus={() => setHovered(i)}
                onBlur={() => setHovered(null)}
                className="cursor-pointer outline-none"
              />
              <circle
                cx={xFor(i)}
                cy={yFor(p.value)}
                r={5}
                fill={color}
                stroke="var(--color-paper-card)"
                strokeWidth={2}
                className="pointer-events-none"
              />
            </g>
          ))}
        </svg>

        {hoveredPoint && (
          <div
            className="absolute z-10 pointer-events-none bg-ink text-paper text-xs rounded-lg px-3 py-2 shadow-lg -translate-x-1/2"
            style={{
              left: xFor(hovered as number),
              top: Math.max(0, yFor(hoveredPoint.value) - 12),
              transform: "translate(-50%, -100%)",
              minWidth: 160,
            }}
          >
            <div className="font-semibold mb-1">{hoveredPoint.tooltipTitle}</div>
            {hoveredPoint.tooltipLines.map((line) => (
              <div key={line.label} className="flex justify-between gap-3 text-paper/80">
                <span>{line.label}</span>
                <span className="font-mono font-medium text-paper">{line.value}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
