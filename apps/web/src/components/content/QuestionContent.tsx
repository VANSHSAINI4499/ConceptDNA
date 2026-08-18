import MathText from "@/components/MathText";

interface QuestionContentProps {
  text: string | null | undefined;
  className?: string;
}

// Renders a question stem through the canonical content pipeline
// (lib/content/mathSegments + renderSegments). A thin, semantically-named
// wrapper over MathText — Phase 2/17 of the formatting spec ask for one
// canonical renderer used everywhere, addressed by every content component
// funneling through the same splitSegments/renderSegmentNodes pair, not by
// reimplementing rendering per surface.
export default function QuestionContent({ text, className }: QuestionContentProps) {
  return <MathText text={text} className={className} />;
}
