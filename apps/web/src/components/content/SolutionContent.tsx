import type { ReactNode } from "react";
import type { Segment } from "@/lib/content/mathSegments";
import { parseSolution, type SolutionBlock } from "@/lib/content/solutionParser";
import { renderSegmentNodes } from "@/components/content/renderSegments";

interface SolutionContentProps {
  text: string | null | undefined;
  className?: string;
}

// A block reads as "formula-only" when, once trimmed of purely
// punctuation/whitespace text segments, exactly one math segment remains —
// e.g. a sentence that was just "$A_1\sqrt{k_1} = A_2\sqrt{k_2}$." after
// splitting. Only these get the centered FormulaBlock treatment (Phase 8:
// "Only mathematical expressions should use math presentation... Do not
// put every sentence into a formula block") — prose that merely *contains*
// an equation stays inline text.
function soleFormula(segments: Segment[]): Segment | null {
  const mathSegments = segments.filter((s) => s.type === "math");
  if (mathSegments.length !== 1) return null;
  const nonTrivialText = segments.some(
    (s) => s.type === "text" && s.content.replace(/[\s.,:;]/g, "").length > 0,
  );
  if (nonTrivialText) return null;
  return mathSegments[0];
}

function FormulaBlock({ segment, keyPrefix }: { segment: Segment; keyPrefix: string }) {
  return (
    <div className="my-2 rounded-md border border-ink-60/15 bg-ink/[0.03] px-4 py-3 text-center overflow-x-auto">
      {renderSegmentNodes([{ ...segment, display: false }], keyPrefix)}
    </div>
  );
}

function SolutionStep({
  label,
  segments,
  keyPrefix,
}: {
  label: string | null;
  segments: Segment[];
  keyPrefix: string;
}) {
  const formula = soleFormula(segments);
  return (
    <li className="flex items-start gap-3">
      <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-ink/10 font-mono text-[11px] font-semibold text-ink-60">
        {label ?? "•"}
      </span>
      <div className="flex-1 text-sm leading-relaxed text-ink">
        {formula ? (
          <FormulaBlock segment={formula} keyPrefix={keyPrefix} />
        ) : (
          renderSegmentNodes(segments, keyPrefix)
        )}
      </div>
    </li>
  );
}

function Paragraph({ segments, keyPrefix }: { segments: Segment[]; keyPrefix: string }) {
  const formula = soleFormula(segments);
  if (formula) {
    return <FormulaBlock segment={formula} keyPrefix={keyPrefix} />;
  }
  return (
    <p className="text-sm leading-relaxed text-ink">{renderSegmentNodes(segments, keyPrefix)}</p>
  );
}

function renderBlocks(blocks: SolutionBlock[]): ReactNode {
  const allSteps = blocks.every((b) => b.kind === "step");
  if (allSteps) {
    return (
      <ol className="space-y-3">
        {blocks.map((b, i) =>
          b.kind === "step" ? (
            <SolutionStep key={i} label={b.label} segments={b.segments} keyPrefix={`s${i}-`} />
          ) : null,
        )}
      </ol>
    );
  }
  return (
    <div className="space-y-3">
      {blocks.map((b, i) => (
        <Paragraph key={i} segments={b.segments} keyPrefix={`p${i}-`} />
      ))}
    </div>
  );
}

// Canonical renderer for AI-generated explanation/solution text (Phase 5/6
// of the formatting spec). Never fabricates Given/Formula/Calculation
// section labels the source doesn't already have — it only (a) preserves
// structure the source already committed to (numbered/bulleted lines,
// "steps" mode) or (b) improves readability of one run-on paragraph by
// breaking it at real sentence boundaries ("sentences" mode), falling back
// to the original text as clean prose ("prose" mode) when neither applies.
// See lib/content/solutionParser.ts for the parsing rules and
// docs/student-content-formatting-audit.md for the audit evidence behind
// each mode's real-world frequency.
export default function SolutionContent({ text, className }: SolutionContentProps) {
  const parsed = parseSolution(text);
  if (!parsed) return null;

  return <div className={className}>{renderBlocks(parsed.blocks)}</div>;
}
