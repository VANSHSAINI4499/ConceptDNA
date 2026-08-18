import { useMemo } from "react";
import { splitSegments } from "@/lib/content/mathSegments";
import { renderSegmentNodes } from "@/components/content/renderSegments";

interface MathTextProps {
  text: string | null | undefined;
  className?: string;
}

// Canonical renderer for question/option/explanation content from the
// database: delimited LaTeX ($...$, $$...$$, \(...\), \[...\]) and bare
// LaTeX embedded in plain text (e.g. "4\text{ cm/s}") both typeset
// correctly, and ordinary prose passes through untouched. This is the only
// place question content should be rendered anywhere in the app — student
// exam player, results/solutions, AI explanations, and the admin question
// editor's preview all go through this component (directly, or via
// OptionContent/QuestionContent/SolutionContent, which use the same
// splitSegments/renderSegmentNodes pipeline) so a fix here fixes every
// surface at once.
export default function MathText({ text, className }: MathTextProps) {
  const segments = useMemo(() => (text ? splitSegments(text) : []), [text]);

  if (!text) return null;

  return <span className={className}>{renderSegmentNodes(segments)}</span>;
}
