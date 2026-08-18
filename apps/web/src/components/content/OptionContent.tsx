import MathText from "@/components/MathText";

interface OptionContentProps {
  text: string | null | undefined;
  className?: string;
}

// Renders option content (option_type "text" | "latex") through the same
// canonical pipeline as question stems and solutions. This is the fix for
// the reported "-COOH\ -OH\ -CHO" artifact — a bare backslash-space
// separator normalized once in lib/content/normalize.ts, not patched here
// or on any other single surface.
export default function OptionContent({ text, className }: OptionContentProps) {
  return <MathText text={text} className={className} />;
}
