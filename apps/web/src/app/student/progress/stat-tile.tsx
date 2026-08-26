interface StatTileProps {
  label: string;
  value: string;
  delta?: number | null; // percentage-point change; colored +/- when present
  hint?: string;
}

export default function StatTile({ label, value, delta, hint }: StatTileProps) {
  return (
    <div className="p-4 rounded-lg border border-ink-60/15 bg-paper-card">
      <span className="block text-[10px] font-mono uppercase tracking-wider text-ink-60 mb-1.5">{label}</span>
      <div className="flex items-baseline gap-2 flex-wrap">
        <span className="font-mono text-xl font-bold tabular-nums text-ink">{value}</span>
        {delta != null && delta !== 0 && (
          <span className={`text-xs font-mono font-semibold ${delta > 0 ? "text-helix" : "text-signal"}`}>
            {delta > 0 ? "+" : ""}
            {delta}%
          </span>
        )}
      </div>
      {hint && <span className="block text-[10px] text-ink-60 mt-1">{hint}</span>}
    </div>
  );
}
