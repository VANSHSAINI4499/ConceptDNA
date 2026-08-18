import OptionContent from "@/components/content/OptionContent";

interface FinalAnswerProps {
  label: string | null;
  content: string;
  className?: string;
}

// Displays the verified correct option, already known and approved
// server-side (Rules.md: the server is always the source of truth for the
// question bank). This component never derives or guesses an answer from
// prose — it only presents data the backend already supplied (Phase 9 of
// the formatting spec), through the same OptionContent pipeline every
// other option uses so formatting stays identical.
export default function FinalAnswer({ label, content, className }: FinalAnswerProps) {
  return (
    <div
      className={`flex items-start gap-3 rounded-lg border border-helix/30 bg-helix/5 px-4 py-3 ${className ?? ""}`}
    >
      <span className="mt-0.5 shrink-0 font-mono text-[11px] font-semibold uppercase tracking-wide text-helix">
        Final Answer
      </span>
      <div className="flex items-start gap-2 text-sm font-medium text-ink">
        {label && <span className="font-mono text-ink-60">({label})</span>}
        <OptionContent text={content} />
      </div>
    </div>
  );
}
