// Design.md: Helix = success/primary, Signal = attention (amber, never red —
// red reads as failure to anxious students), Ink-60 = neutral/secondary,
// Rank = AIR and rank metrics.
type Tone = "helix" | "signal" | "neutral" | "rank";

const TONE_CLASSES: Record<Tone, string> = {
  helix: "bg-helix/10 text-helix border-helix/30",
  signal: "bg-signal/10 text-signal border-signal/30",
  neutral: "bg-ink-60/10 text-ink-60 border-ink-60/30",
  rank: "bg-rank/10 text-rank border-rank/30",
};

export default function Badge({ tone, children }: { tone: Tone; children: React.ReactNode }) {
  return (
    <span
      className={`inline-flex items-center rounded border px-2 py-0.5 text-xs font-medium ${TONE_CLASSES[tone]}`}
    >
      {children}
    </span>
  );
}
