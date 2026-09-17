import MathText from "@/components/MathText";

interface StructuredQuestionContentProps {
  questionType: string;
  // The raw JSONB column (app.ai_pipeline.question_structure's shapes —
  // Structured-question-content initiative, Phase 2/3). Loosely typed
  // (Record<string, unknown>) because it comes straight off a JSONB column
  // with no server-side guarantee beyond "an object, or null" — this
  // component is the one place that actually trusts and narrows its shape,
  // and it does so defensively: anything unexpected falls back to
  // rendering nothing rather than crashing or showing malformed content.
  structuredContent: Record<string, unknown> | null | undefined;
  className?: string;
}

function isStringRecord(value: unknown): value is Record<string, string> {
  if (!value || typeof value !== "object" || Array.isArray(value)) return false;
  return Object.values(value).every((v) => typeof v === "string");
}

function isStringArray(value: unknown): value is string[] {
  return Array.isArray(value) && value.every((v) => typeof v === "string");
}

// A supplementary, clarifying view of the question's own structure — never
// a replacement for the stem text, which still renders in full above this
// (see test-player.tsx / solutions-viewer.tsx / question-editor.tsx). Real
// table UI for match_following, a distinct Assertion/Reason block, and a
// numbered statement list — falls back to rendering nothing whenever
// structuredContent is null/empty/an unexpected shape, so a question with
// no structured_content yet (the common case until Phase 3's backfill
// reaches it, or for single_correct/image_dependent questions, which never
// have one) looks exactly as it did before this component existed.
export default function StructuredQuestionContent({
  questionType,
  structuredContent,
  className,
}: StructuredQuestionContentProps) {
  if (!structuredContent) return null;

  if (questionType === "match_following") {
    const listI = structuredContent["list_i"];
    const listII = structuredContent["list_ii"];
    if (!isStringRecord(listI) || !isStringRecord(listII)) return null;
    const letters = Object.keys(listI).sort();
    // Real bug caught during Phase 4's own browser verification: sorting by
    // string length ("I" < "II"/"IV" < "III") silently swapped III and IV's
    // rows, pairing (C) with "Pyramidal" instead of "Angular" — wrong
    // content shown for a real exam question. Roman numerals need their own
    // canonical order, not a length/alpha sort.
    const ROMAN_ORDER = ["I", "II", "III", "IV", "V", "VI"];
    const romans = Object.keys(listII).sort((a, b) => ROMAN_ORDER.indexOf(a) - ROMAN_ORDER.indexOf(b));
    if (letters.length === 0 || romans.length === 0) return null;
    const rowCount = Math.max(letters.length, romans.length);

    return (
      <div className={`rounded-lg border border-ink-60/20 bg-paper overflow-hidden ${className ?? ""}`}>
        <div className="px-4 pt-3 text-[10px] uppercase tracking-wide text-ink-60">Comparison Table</div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-ink border-collapse">
            <thead>
              <tr className="border-b border-ink-60/15 text-ink-60 text-xs uppercase tracking-wide">
                <th className="text-left font-semibold px-4 py-2 w-1/2">List-I</th>
                <th className="text-left font-semibold px-4 py-2 w-1/2">List-II</th>
              </tr>
            </thead>
            <tbody>
              {Array.from({ length: rowCount }).map((_, i) => {
                const letter = letters[i];
                const roman = romans[i];
                return (
                  <tr key={i} className="border-t border-ink-60/10 align-top">
                    <td className="px-4 py-2">
                      {letter && (
                        <span className="flex gap-2">
                          <span className="font-mono text-xs font-semibold text-ink-60 shrink-0">({letter})</span>
                          <MathText text={listI[letter]} className="leading-snug" />
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-2">
                      {roman && (
                        <span className="flex gap-2">
                          <span className="font-mono text-xs font-semibold text-ink-60 shrink-0">({roman})</span>
                          <MathText text={listII[roman]} className="leading-snug" />
                        </span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  if (questionType === "assertion_reason") {
    const assertion = structuredContent["assertion"];
    const reason = structuredContent["reason"];
    if (typeof assertion !== "string" || typeof reason !== "string") return null;

    return (
      <div className={`rounded-lg border border-ink-60/20 bg-paper divide-y divide-ink-60/10 ${className ?? ""}`}>
        <div className="px-4 py-3">
          <span className="text-[10px] uppercase tracking-wide text-ink-60">Assertion (A)</span>
          <MathText text={assertion} className="mt-1 block text-sm text-ink leading-relaxed" />
        </div>
        <div className="px-4 py-3">
          <span className="text-[10px] uppercase tracking-wide text-ink-60">Reason (R)</span>
          <MathText text={reason} className="mt-1 block text-sm text-ink leading-relaxed" />
        </div>
      </div>
    );
  }

  if (questionType === "statement_pair" || questionType === "multi_statement_count") {
    const statements = structuredContent["statements"];
    if (!isStringArray(statements) || statements.length === 0) return null;
    const numerals = ["I", "II", "III", "IV", "V", "VI"];

    return (
      <div className={`rounded-lg border border-ink-60/20 bg-paper divide-y divide-ink-60/10 ${className ?? ""}`}>
        {statements.map((text, i) => (
          <div key={i} className="px-4 py-3">
            <span className="text-[10px] uppercase tracking-wide text-ink-60">
              Statement {numerals[i] ?? i + 1}
            </span>
            <MathText text={text} className="mt-1 block text-sm text-ink leading-relaxed" />
          </div>
        ))}
      </div>
    );
  }

  return null;
}
